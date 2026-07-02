// Command reduce is a Go normal-order reducer for the Lambda Conformance Kit.
//
// Usage:  reduce [<max_steps>]
//
// It reads a portable-format lambda term from stdin, reduces it to normal
// form using the normal-order (leftmost-outermost) strategy, and prints the
// canonical de Bruijn string to stdout.
//
// The parser, capture-avoiding substitution, and reduction strategy are an
// independent re-implementation of the Python path (tools/parse.py,
// tools/subst.py, reducers/normal_order/reduce.py). Because the output is the
// de Bruijn canonical form, any correct capture-avoiding substitution yields
// an alpha-equivalent result that canonicalizes identically.
//
// Exit codes: 0 success, 1 parse error, 2 step bound exceeded.
package main

import (
	"fmt"
	"io"
	"os"
	"strconv"
)

// ---------------------------------------------------------------------------
// AST  (tagged union: kind is 'v' Var, 'l' Lam, 'a' App)
// ---------------------------------------------------------------------------

type Term struct {
	kind  byte
	name  string // Var
	param string // Lam
	body  *Term  // Lam
	fn    *Term  // App
	arg   *Term  // App
}

func newVar(name string) *Term       { return &Term{kind: 'v', name: name} }
func newLam(p string, b *Term) *Term { return &Term{kind: 'l', param: p, body: b} }
func newApp(f, a *Term) *Term        { return &Term{kind: 'a', fn: f, arg: a} }

// ---------------------------------------------------------------------------
// Tokenizer  (same grammar as tools/parse.py)
// ---------------------------------------------------------------------------

func isIdentStart(c byte) bool {
	return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'
}

func isIdentPart(c byte) bool {
	return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
		(c >= '0' && c <= '9') || c == '_' || c == '-' || c == '\'' || c == '?'
}

func tokenize(src string) ([]string, error) {
	tokens := make([]string, 0, 8)
	i, n := 0, len(src)
	for i < n {
		c := src[i]
		switch {
		case c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f':
			i++
		case c == ';': // comment to end of line
			for i < n && src[i] != '\n' {
				i++
			}
		case c == '(' || c == ')' || c == '\\' || c == '.':
			tokens = append(tokens, string(c))
			i++
		case isIdentStart(c):
			j := i
			for j < n && isIdentPart(src[j]) {
				j++
			}
			tokens = append(tokens, src[i:j])
			i = j
		default:
			return nil, fmt.Errorf("unexpected character %q at position %d", rune(c), i)
		}
	}
	return tokens, nil
}

// ---------------------------------------------------------------------------
// Parser  (recursive descent, mirroring tools/parse.py)
//   term    ::= '\\' var '.' term | app
//   app     ::= primary (primary)*          ;; left-associative; '\\' ends app
//   primary ::= var | '(' term ')'
// ---------------------------------------------------------------------------

type parser struct {
	tokens []string
	i      int
}

func isIdentifier(tok string) bool {
	if tok == "" || !isIdentStart(tok[0]) {
		return false
	}
	for k := 1; k < len(tok); k++ {
		if !isIdentPart(tok[k]) {
			return false
		}
	}
	return true
}

func (p *parser) peek() string {
	if p.i < len(p.tokens) {
		return p.tokens[p.i]
	}
	return ""
}

func (p *parser) parsePrimary() (*Term, error) {
	tok := p.peek()
	if tok == "" {
		return nil, fmt.Errorf("unexpected end of input")
	}
	if tok == "(" {
		p.i++
		t, err := p.parseTerm()
		if err != nil {
			return nil, err
		}
		if p.peek() != ")" {
			return nil, fmt.Errorf("expected ')'")
		}
		p.i++
		return t, nil
	}
	if isIdentifier(tok) {
		p.i++
		return newVar(tok), nil
	}
	return nil, fmt.Errorf("unexpected token %q", tok)
}

func (p *parser) parseApp() (*Term, error) {
	fn, err := p.parsePrimary()
	if err != nil {
		return nil, err
	}
	for {
		tok := p.peek()
		if tok == "" || tok == ")" || tok == "\\" {
			break
		}
		arg, err := p.parsePrimary()
		if err != nil {
			return nil, err
		}
		fn = newApp(fn, arg)
	}
	return fn, nil
}

func (p *parser) parseTerm() (*Term, error) {
	if p.peek() == "\\" {
		p.i++
		param := p.peek()
		if param == "" || !isIdentifier(param) {
			return nil, fmt.Errorf("expected parameter name after '\\'")
		}
		p.i++
		if p.peek() != "." {
			return nil, fmt.Errorf("expected '.' after lambda parameter")
		}
		p.i++
		body, err := p.parseTerm()
		if err != nil {
			return nil, err
		}
		return newLam(param, body), nil
	}
	return p.parseApp()
}

func parse(src string) (*Term, error) {
	tokens, err := tokenize(src)
	if err != nil {
		return nil, err
	}
	if len(tokens) == 0 {
		return nil, fmt.Errorf("empty term")
	}
	p := &parser{tokens: tokens}
	t, err := p.parseTerm()
	if err != nil {
		return nil, err
	}
	if p.i != len(tokens) {
		return nil, fmt.Errorf("unexpected token %q at position %d", p.peek(), p.i)
	}
	return t, nil
}

// ---------------------------------------------------------------------------
// Free variables
// ---------------------------------------------------------------------------

func freeVars(t *Term) map[string]bool {
	out := make(map[string]bool)
	var walk func(x *Term)
	walk = func(x *Term) {
		switch x.kind {
		case 'v':
			out[x.name] = true
		case 'l':
			walk(x.body)
			delete(out, x.param)
		case 'a':
			walk(x.fn)
			walk(x.arg)
		}
	}
	walk(t)
	return out
}

// ---------------------------------------------------------------------------
// Capture-avoiding substitution  (same algorithm as tools/subst.py)
// ---------------------------------------------------------------------------

// freshName returns the lowest "_v{i}" not in used.
func freshName(used map[string]bool) string {
	for i := 0; ; i++ {
		cand := "_v" + strconv.Itoa(i)
		if !used[cand] {
			return cand
		}
	}
}

// subst returns [repl / name] t with capture avoidance.
func subst(t *Term, name string, repl *Term) *Term {
	switch t.kind {
	case 'v':
		if t.name == name {
			return repl
		}
		return t
	case 'a':
		return newApp(subst(t.fn, name, repl), subst(t.arg, name, repl))
	case 'l':
		if t.param == name {
			return t // shadowing: name is not free in body
		}
		if fvRepl := freeVars(repl); fvRepl[t.param] {
			// alpha-convert the bound variable to avoid capture.
			used := freeVars(t.body)
			for k := range fvRepl {
				used[k] = true
			}
			used[name] = true
			np := freshName(used)
			body := subst(t.body, t.param, newVar(np))
			return newLam(np, subst(body, name, repl))
		}
		return newLam(t.param, subst(t.body, name, repl))
	}
	panic("unreachable")
}

// ---------------------------------------------------------------------------
// Step bound
// ---------------------------------------------------------------------------

type stepBound struct{ max, steps int }

type stepBoundExceeded struct{ msg string }

func (e *stepBoundExceeded) Error() string { return e.msg }

func (b *stepBound) tick() {
	b.steps++
	if b.steps > b.max {
		panic(&stepBoundExceeded{
			fmt.Sprintf("step bound exceeded: %d > %d", b.steps, b.max),
		})
	}
}

// ---------------------------------------------------------------------------
// Normal-order reduction to normal form  (same as reducers/normal_order/reduce.py)
// ---------------------------------------------------------------------------

func reduceNf(t *Term, b *stepBound) *Term {
	switch t.kind {
	case 'l':
		return newLam(t.param, reduceNf(t.body, b))
	case 'a':
		fw := reduceWhff(t.fn, b)
		if fw.kind == 'l' {
			b.tick()
			return reduceNf(subst(fw.body, fw.param, t.arg), b)
		}
		return newApp(reduceNf(fw, b), reduceNf(t.arg, b))
	default:
		return t
	}
}

// reduceWhff reduces to weak-head normal form (the outermost redex only).
func reduceWhff(t *Term, b *stepBound) *Term {
	if t.kind == 'a' {
		fw := reduceWhff(t.fn, b)
		if fw.kind == 'l' {
			b.tick()
			return reduceWhff(subst(fw.body, fw.param, t.arg), b)
		}
		return newApp(fw, t.arg)
	}
	return t
}

// ---------------------------------------------------------------------------
// De Bruijn canonical string  (matches canonical/debruijn.py)
//
// env is ordered innermost-first: env[0] is the most recent binder.
// ---------------------------------------------------------------------------

func dbStr(t *Term, env []string) string {
	switch t.kind {
	case 'v':
		for i, n := range env {
			if n == t.name {
				return strconv.Itoa(i)
			}
		}
		return t.name // free variable, preserved by name
	case 'l':
		return "(\u03bb " + dbStr(t.body, append([]string{t.param}, env...)) + ")"
	case 'a':
		return "(" + dbStr(t.fn, env) + " " + dbStr(t.arg, env) + ")"
	}
	panic("unreachable")
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

func main() {
	maxSteps := 10000
	if len(os.Args) > 1 {
		v, err := strconv.Atoi(os.Args[1])
		if err != nil || v < 1 {
			fmt.Fprintln(os.Stderr, "Invalid max_steps argument:", os.Args[1])
			os.Exit(1)
		}
		maxSteps = v
	}

	data, err := io.ReadAll(os.Stdin)
	if err != nil {
		fmt.Fprintln(os.Stderr, "read error:", err)
		os.Exit(1)
	}

	term, err := parse(string(data))
	if err != nil {
		fmt.Fprintln(os.Stderr, "Parse error:", err)
		os.Exit(1)
	}

	defer func() {
		if r := recover(); r != nil {
			if sbe, ok := r.(*stepBoundExceeded); ok {
				fmt.Fprintln(os.Stderr, sbe.msg)
				os.Exit(2)
			}
			panic(r)
		}
	}()

	b := &stepBound{max: maxSteps}
	nf := reduceNf(term, b)
	fmt.Println(dbStr(nf, nil))
}
