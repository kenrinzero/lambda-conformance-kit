#!/usr/bin/env node
/**
 * JS normal-order reducer for the Lambda Conformance Kit.
 *
 * Usage: node reduce.js [<max_steps>]
 *   Reads a portable-format lambda term from stdin,
 *   reduces it to normal form using the normal-order strategy,
 *   and prints the canonical de Bruijn string to stdout.
 *
 * Exit code 0 on success, 1 on parse error, 2 on step-bound exceeded.
 */

"use strict";

// ---------------------------------------------------------------------------
// AST
// ---------------------------------------------------------------------------

class Var {
  constructor(name) {
    this.name = name;
  }
}

class Lam {
  constructor(param, body) {
    this.param = param;
    this.body = body;
  }
}

class App {
  constructor(func, arg) {
    this.func = func;
    this.arg = arg;
  }
}

// ---------------------------------------------------------------------------
// Parser (same grammar as tools/parse.py)
// ---------------------------------------------------------------------------

const IDENT_START = /^[A-Za-z_]$/;
const IDENT_PART  = /^[A-Za-z0-9_\-'?]$/;

function isIdentStart(c) {
  return IDENT_START.test(c);
}

function isIdentPart(c) {
  return IDENT_PART.test(c);
}

function isIdentifier(token) {
  if (token.length === 0) return false;
  if (!isIdentStart(token[0])) return false;
  for (let i = 1; i < token.length; i++) {
    if (!isIdentPart(token[i])) return false;
  }
  return true;
}

function tokenize(source) {
  const tokens = [];
  let i = 0;
  while (i < source.length) {
    const c = source[i];
    if (/\s/.test(c)) {
      i++;
      continue;
    }
    if (c === ";") {
      while (i < source.length && source[i] !== "\n") i++;
      continue;
    }
    if ("()\\.".includes(c)) {
      tokens.push(c);
      i++;
      continue;
    }
    if (isIdentStart(c)) {
      let j = i;
      while (j < source.length && isIdentPart(source[j])) j++;
      tokens.push(source.slice(i, j));
      i = j;
      continue;
    }
    throw new ParseError(`Unexpected character '${c}' at position ${i}`);
  }
  return tokens;
}

class ParseError extends Error {
  constructor(msg) {
    super(msg);
    this.name = "ParseError";
  }
}

function parse(source) {
  const tokens = tokenize(source);
  if (tokens.length === 0) throw new ParseError("Empty term");
  let i = 0;

  function peek() {
    return i < tokens.length ? tokens[i] : null;
  }

  function parsePrimary() {
    const tok = peek();
    if (tok === null) throw new ParseError("Unexpected end of input");
    if (tok === "(") {
      i++;
      const term = parseTerm();
      if (peek() !== ")") throw new ParseError("Expected ')'");
      i++;
      return term;
    }
    if (isIdentifier(tok)) {
      i++;
      return new Var(tok);
    }
    throw new ParseError(`Unexpected token '${tok}'`);
  }

  function parseApp() {
    let func = parsePrimary();
    while (true) {
      const tok = peek();
      if (tok === null || tok === ")" || tok === "\\") break;
      const arg = parsePrimary();
      func = new App(func, arg);
    }
    return func;
  }

  function parseTerm() {
    const tok = peek();
    if (tok === "\\") {
      i++;
      const param = peek();
      if (param === null || !isIdentifier(param))
        throw new ParseError("Expected parameter name after '\\'");
      i++;
      if (peek() !== ".") throw new ParseError("Expected '.' after lambda parameter");
      i++;
      const body = parseTerm();
      return new Lam(param, body);
    }
    return parseApp();
  }

  const term = parseTerm();
  if (i !== tokens.length)
    throw new ParseError(`Unexpected token '${peek()}' at position ${i}`);
  return term;
}

// ---------------------------------------------------------------------------
// Free variables
// ---------------------------------------------------------------------------

function freeVars(term) {
  if (term instanceof Var) {
    return new Set([term.name]);
  } else if (term instanceof Lam) {
    const vars = freeVars(term.body);
    vars.delete(term.param);
    return vars;
  } else if (term instanceof App) {
    return new Set([...freeVars(term.func), ...freeVars(term.arg)]);
  }
  throw new TypeError("Unknown term type");
}

// ---------------------------------------------------------------------------
// Capture-avoiding substitution  (same algorithm as tools/subst.py)
// ---------------------------------------------------------------------------

let freshCounter = 0;

function freshName(avoid) {
  while (true) {
    const candidate = `_v${freshCounter++}`;
    if (!avoid.has(candidate)) return candidate;
  }
}

function subst(term, varName, replacement) {
  if (term instanceof Var) {
    return term.name === varName ? replacement : term;
  }
  if (term instanceof App) {
    return new App(
      subst(term.func, varName, replacement),
      subst(term.arg, varName, replacement)
    );
  }
  if (term instanceof Lam) {
    if (term.param === varName) {
      return term; // shadowing — variable is not free in body
    }
    const fvReplacement = freeVars(replacement);
    if (fvReplacement.has(term.param)) {
      // α-convert the bound variable to avoid capture
      const avoid = new Set([...freeVars(term.body), ...fvReplacement, varName]);
      const newParam = freshName(avoid);
      const renamedBody = subst(term.body, term.param, new Var(newParam));
      return new Lam(newParam, subst(renamedBody, varName, replacement));
    }
    return new Lam(term.param, subst(term.body, varName, replacement));
  }
  throw new TypeError("Unknown term type");
}

// ---------------------------------------------------------------------------
// Normal-order reduction (same algorithm as reducers/normal_order/reduce.py)
// ---------------------------------------------------------------------------

class StepBoundExceeded extends Error {
  constructor(msg) {
    super(msg);
    this.name = "StepBoundExceeded";
  }
}

class StepBound {
  constructor(maxSteps) {
    this.maxSteps = maxSteps;
    this.steps = 0;
  }

  tick(n = 1) {
    this.steps += n;
    if (this.steps > this.maxSteps) {
      throw new StepBoundExceeded(
        `step bound exceeded: ${this.steps} > ${this.maxSteps}`
      );
    }
  }
}

function reduceWhnf(term, bound) {
  if (term instanceof App) {
    const funcWhnf = reduceWhnf(term.func, bound);
    if (funcWhnf instanceof Lam) {
      bound.tick();
      return reduceWhnf(subst(funcWhnf.body, funcWhnf.param, term.arg), bound);
    }
    return new App(funcWhnf, term.arg);
  }
  return term;
}

function reduceNf(term, bound) {
  if (term instanceof Lam) {
    return new Lam(term.param, reduceNf(term.body, bound));
  }
  if (term instanceof App) {
    const funcWhnf = reduceWhnf(term.func, bound);
    if (funcWhnf instanceof Lam) {
      bound.tick();
      return reduceNf(subst(funcWhnf.body, funcWhnf.param, term.arg), bound);
    }
    return new App(reduceNf(funcWhnf, bound), reduceNf(term.arg, bound));
  }
  return term;
}

// ---------------------------------------------------------------------------
// De Bruijn conversion (matches canonical/debruijn.py output format)
// ---------------------------------------------------------------------------

function toDeBruijn(term, env = []) {
  if (term instanceof Var) {
    const idx = env.indexOf(term.name);
    if (idx !== -1) return { kind: "var", index: idx };
    return { kind: "free", name: term.name };
  }
  if (term instanceof Lam) {
    return {
      kind: "lam",
      body: toDeBruijn(term.body, [term.param, ...env]),
    };
  }
  if (term instanceof App) {
    return {
      kind: "app",
      func: toDeBruijn(term.func, env),
      arg: toDeBruijn(term.arg, env),
    };
  }
  throw new TypeError("Unknown term type");
}

function dbToStr(db) {
  switch (db.kind) {
    case "var":
      return String(db.index);
    case "free":
      return db.name;
    case "lam":
      return `(λ ${dbToStr(db.body)})`;
    case "app":
      return `(${dbToStr(db.func)} ${dbToStr(db.arg)})`;
    default:
      throw new TypeError("Unknown db kind");
  }
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

function main() {
  const args = process.argv.slice(2);
  const maxSteps = args.length > 0 ? parseInt(args[0], 10) : 10000;
  if (isNaN(maxSteps) || maxSteps < 1) {
    console.error("Invalid max_steps argument:", args[0]);
    process.exit(1);
  }

  // Read all of stdin
  const chunks = [];
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => chunks.push(chunk));
  process.stdin.on("end", () => {
    const source = chunks.join("");
    let term;
    try {
      term = parse(source);
    } catch (e) {
      if (e instanceof ParseError) {
        console.error("Parse error:", e.message);
        process.exit(1);
      }
      throw e;
    }

    const bound = new StepBound(maxSteps);
    try {
      const nf = reduceNf(term, bound);
      const db = toDeBruijn(nf);
      console.log(dbToStr(db));
    } catch (e) {
      if (e instanceof StepBoundExceeded) {
        console.error(e.message);
        process.exit(2);
      }
      throw e;
    }
  });
}

main();
