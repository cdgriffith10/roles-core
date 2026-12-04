// TS/JS builder sub-role, Tier 0. Selects exactly the rules in lints.txt.
// The hook runs ESLint with --no-config-lookup --no-inline-config -c <this file>, so a repo's own
// config and any eslint-disable comment have no effect (Option 1 universal zero suppressions).
// Plugins load from $TSJS_LINT_HOME/node_modules (see ts-js-lint-hook.py); the hook sets cwd to
// the edited file's folder, which is the type-aware root.
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import path from "node:path";

const home = process.env.TSJS_LINT_HOME;
if (!home) throw new Error("TSJS_LINT_HOME is not set");
const req = createRequire(path.join(home, "package.json"));
const load = async (name) => {
  const mod = await import(pathToFileURL(req.resolve(name)).href);
  return mod.default ?? mod;
};
const tseslint = await load("typescript-eslint");
const functional = await load("eslint-plugin-functional");

const here = import.meta.dirname;

export default [
  {
    files: ["**/*.{ts,tsx,mts,cts,js,jsx,mjs,cjs}"],
    languageOptions: {
      parser: tseslint.parser,
      parserOptions: {
        // TSJS_DEFAULT_PROJECT=0 is the hook's second try, for a file a repo tsconfig already covers
        // (typescript-eslint refuses a default project for such a file).
        projectService: process.env.TSJS_DEFAULT_PROJECT === "0" ? true : {
          allowDefaultProject: ["*.ts", "*.tsx", "*.mts", "*.cts", "*.js", "*.jsx", "*.mjs", "*.cjs"],
          defaultProject: path.join(here, "tsconfig.lint.json"),
        },
        tsconfigRootDir: process.cwd(),
        ecmaFeatures: { jsx: true },
      },
    },
    linterOptions: { reportUnusedDisableDirectives: "off" },
    plugins: { "@typescript-eslint": tseslint.plugin, functional },
    rules: {
      // type escapes
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/ban-ts-comment": ["error", {
        "ts-expect-error": true, "ts-ignore": true, "ts-nocheck": true, "ts-check": false }],
      "@typescript-eslint/no-non-null-assertion": "error",
      "@typescript-eslint/consistent-type-assertions": ["error", { assertionStyle: "never" }],
      "@typescript-eslint/no-unsafe-type-assertion": "error",
      "@typescript-eslint/no-unnecessary-type-assertion": "error",
      "@typescript-eslint/no-unsafe-assignment": "error",
      "@typescript-eslint/no-unsafe-argument": "error",
      "@typescript-eslint/no-unsafe-return": "error",
      "@typescript-eslint/no-unnecessary-condition": "error",
      "@typescript-eslint/no-useless-default-assignment": "error",
      "@typescript-eslint/no-unsafe-function-type": "error",
      "@typescript-eslint/no-namespace": "error",
      // swallowed and blind errors, errors as values
      "no-empty": ["error", { allowEmptyCatch: false }],
      "no-useless-catch": "error",
      "preserve-caught-error": "error",
      "@typescript-eslint/only-throw-error": "error",
      "@typescript-eslint/use-unknown-in-catch-callback-variable": "error",
      "functional/no-throw-statements": "error",
      "functional/no-promise-reject": "error",
      // promises
      "@typescript-eslint/no-floating-promises": "error",
      "@typescript-eslint/no-misused-promises": "error",
      "@typescript-eslint/await-thenable": "error",
      "@typescript-eslint/require-await": "error",
      "@typescript-eslint/return-await": ["error", "in-try-catch"],
      "no-async-promise-executor": "error",
      "no-promise-executor-return": "error",
      // debug leftovers and dead code
      "no-console": "error",
      "no-debugger": "error",
      "no-alert": "error",
      "@typescript-eslint/no-unused-vars": "error",
      "no-warning-comments": ["error", { terms: ["todo", "fixme", "xxx", "hack"], location: "anywhere" }],
      // size and complexity
      "complexity": ["error", 8],
      "max-depth": ["error", 3],
      "max-params": ["error", 4],
      "max-statements": ["error", 30],
      "max-nested-callbacks": ["error", 3],
      "no-nested-ternary": "error",
      // no mutation, no hidden state
      "no-var": "error",
      "prefer-const": "error",
      "no-param-reassign": ["error", { props: true }],
      "functional/no-let": "error",
      "functional/no-loop-statements": "error",
      "functional/immutable-data": "error",
      "functional/prefer-immutable-types": ["error", {
        enforcement: "None",
        parameters: { enforcement: "ReadonlyShallow" },
      }],
      "functional/no-this-expressions": "error",
      "functional/no-classes": "error",
      "functional/no-class-inheritance": "error",
      // structure
      "no-restricted-syntax": ["error",
        { selector: "TSEnumDeclaration", message: "No enum; use a const object and a union type." },
        { selector: "ExportAllDeclaration", message: "No export *; export names where they are defined." },
        { selector: "ExportDefaultDeclaration", message: "No default export; use a named export." }],
      "eqeqeq": ["error", "always"],
    },
  },
  {
    // JSDoc does not count as a type annotation, so this rule cannot pass in plain JS.
    files: ["**/*.{ts,tsx,mts,cts}"],
    plugins: { "@typescript-eslint": tseslint.plugin },
    rules: {
      "@typescript-eslint/explicit-module-boundary-types": "error",
      "@typescript-eslint/explicit-function-return-type": ["error", { allowExpressions: true }],
    },
  },
];
