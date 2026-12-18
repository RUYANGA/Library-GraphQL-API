/*
 * GraphiQL add-on: argument values go to the Variables tab automatically.
 *
 * When the Explorer adds an argument to a top-level field, for example
 *   createAuthor(input: {name: ""})
 * the query is rewritten to use a variable:
 *   mutation MyMutation($input: CreateAuthorInput!) { createAuthor(input: $input) { ... } }
 * and the Variables tab gets every field of the input, ready to fill in:
 *   { "input": { "name": "", "bio": "", "birthDate": null } }
 *
 * Typing in the query editor is never rewritten. Variables that are no longer
 * used are removed. Fields the user does not want can simply be deleted.
 */
(function () {
  "use strict";

  const G = window.GraphiQL && window.GraphiQL.GraphQL;
  if (!G) return;

  let schema = null;
  // Values of variables removed by unticking, restored if the argument is ticked again.
  const remembered = {};
  fetch(window.location.pathname, {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify({ query: G.getIntrospectionQuery() }),
  })
    .then((response) => response.json())
    .then((result) => { schema = G.buildClientSchema(result.data); })
    .catch(() => { /* Add-on stays off; GraphiQL works as usual. */ });

  /** True while the user is typing in the query editor. */
  function isTypingInQueryEditor() {
    const active = document.activeElement;
    return Boolean(active && active.closest && active.closest(".graphiql-query-editor"));
  }

  /** A blank value for a type, shown in the Variables tab for the user to replace. */
  function blankValue(type) {
    const nullable = G.getNullableType(type);
    if (G.isListType(nullable)) return [];
    if (G.isInputObjectType(nullable)) return fillInputObject(nullable, {});
    if (G.isEnumType(nullable)) return nullable.getValues()[0]?.name ?? null;
    switch (nullable.name) {
      case "Int":
      case "Float":
        return 0;
      case "Boolean":
        return false;
      default:
        return "";
    }
  }

  /**
   * Add the input's other fields so the user only has to edit values:
   * required fields get a blank value, fields with a default get that default,
   * and the other optional fields of mutation inputs (`...Input`) get null,
   * which the API reads as "not set" (for updates: "do not change").
   * Filter inputs are not expanded: they have many fields, all optional.
   */
  function fillInputObject(inputType, value) {
    const result = { ...value };
    const isMutationInput = inputType.name.endsWith("Input");
    for (const field of Object.values(inputType.getFields())) {
      if (field.name in result) continue;
      if (field.defaultValue !== undefined) result[field.name] = field.defaultValue;
      else if (G.isNonNullType(field.type)) result[field.name] = blankValue(field.type);
      else if (isMutationInput) result[field.name] = null;
    }
    return result;
  }

  /** Starting value for a variable that has no value yet. */
  function initialValue(type) {
    const named = G.getNullableType(type);
    return G.isInputObjectType(named) ? fillInputObject(named, {}) : blankValue(type);
  }

  function toVariableValue(type, valueNode) {
    const value = G.valueFromASTUntyped(valueNode);
    const named = G.getNullableType(type);
    if (G.isInputObjectType(named) && value && typeof value === "object" && !Array.isArray(value)) {
      return fillInputObject(named, value);
    }
    return value;
  }

  function rootTypeFor(operation) {
    if (operation === "mutation") return schema.getMutationType();
    if (operation === "subscription") return schema.getSubscriptionType();
    return schema.getQueryType();
  }

  function usedVariableNames(node) {
    const names = new Set();
    G.visit(node, {
      VariableDefinition: () => false, // skip the definitions themselves
      Variable: (variable) => { names.add(variable.name.value); },
    });
    return names;
  }

  const fieldKey = (selection) => (selection.alias || selection.name).value;
  const variableNode = (name) => ({ kind: "Variable", name: { kind: "Name", value: name } });
  const definitionFor = (name, type) => ({
    kind: "VariableDefinition",
    variable: variableNode(name),
    type: G.parseType(String(type)),
    directives: [],
  });

  // Top-level fields of each operation after the previous edit, to tell which one was just ticked.
  let previousRootFields = new Map();
  function snapshot(document) {
    previousRootFields = new Map(
      document.definitions
        .filter((d) => d.kind === "OperationDefinition")
        .map((operation, index) => [
          index,
          new Set(operation.selectionSet.selections.filter((s) => s.kind === "Field").map(fieldKey)),
        ]),
    );
  }

  // Start from the query the page opens with (GraphiQL keeps it in the URL).
  try {
    const initial = new URLSearchParams(window.location.search).get("q");
    if (initial) snapshot(G.parse(initial));
  } catch {
    /* Not a valid query yet; the first edit sets the snapshot. */
  }

  /** "createAuthor.input" for each variable used as an argument of a top-level field. */
  function variableOwners(operation) {
    const owners = {};
    for (const selection of operation.selectionSet.selections) {
      if (selection.kind !== "Field") continue;
      for (const argument of selection.arguments || []) {
        if (argument.value.kind === "Variable") {
          owners[argument.value.name.value] = `${selection.name.value}.${argument.name.value}`;
        }
      }
    }
    return owners;
  }

  /**
   * Returns { query, variables } when something changed, otherwise null.
   * Exposed for the GraphiQL page to call from onEditQuery.
   */
  window.moveArgumentsToVariables = function (queryText, variablesText) {
    if (!schema) return null;

    let document;
    try {
      document = G.parse(queryText);
    } catch {
      return null; // Query is mid-edit and not valid yet.
    }
    const before = previousRootFields;
    if (isTypingInQueryEditor()) {
      snapshot(document);
      return null;
    }

    let currentVariables = {};
    if (variablesText && variablesText.trim()) {
      try {
        currentVariables = JSON.parse(variablesText);
      } catch {
        snapshot(document);
        return null; // Never overwrite Variables the user is in the middle of editing.
      }
    }

    let changed = false;
    const values = {};
    let operationIndex = -1;

    const newDocument = G.visit(document, {
      OperationDefinition(operation) {
        operationIndex += 1;
        const rootType = rootTypeFor(operation.operation);
        if (!rootType) return undefined;
        let selections = operation.selectionSet.selections;

        // 1. One mutation or subscription at a time: a newly ticked one replaces the others.
        //    Queries may hold several fields, so they are left alone.
        const seen = before.get(operationIndex);
        if (operation.operation !== "query" && seen) {
          const fresh = selections.filter((s) => s.kind === "Field" && !seen.has(fieldKey(s)));
          if (fresh.length && fresh.length < selections.length) {
            selections = fresh;
            changed = true;
          }
        }

        // 2. Drop variables no longer used, remembering their values for later.
        const owners = variableOwners(operation);
        const used = usedVariableNames({ kind: "SelectionSet", selections });
        const definitions = [];
        for (const definition of operation.variableDefinitions || []) {
          const name = definition.variable.name.value;
          if (used.has(name)) {
            definitions.push(definition);
            if (name in currentVariables) values[name] = currentVariables[name];
          } else {
            if (name in currentVariables) remembered[owners[name] || name] = currentVariables[name];
            changed = true;
          }
        }

        const taken = new Set(definitions.map((d) => d.variable.name.value));
        const uniqueName = (base) => {
          let name = base;
          for (let i = 2; taken.has(name); i += 1) name = `${base}${i}`;
          taken.add(name);
          return name;
        };

        // 3. Move argument values to variables.
        selections = selections.map((selection) => {
          if (selection.kind !== "Field" || !selection.arguments?.length) return selection;
          const fieldDef = rootType.getFields()[selection.name.value];
          if (!fieldDef) return selection;

          const args = selection.arguments.map((argument) => {
            const argDef = fieldDef.args.find((a) => a.name === argument.name.value);
            if (!argDef) return argument;
            const owner = `${selection.name.value}.${argument.name.value}`;

            if (argument.value.kind === "Variable") {
              // The Explorer re-adds `$input` when an argument is ticked again.
              // Give it back its definition and its last value.
              const name = argument.value.name.value;
              if (!taken.has(name)) {
                taken.add(name);
                definitions.push(definitionFor(name, argDef.type));
                values[name] = owner in remembered ? remembered[owner] : initialValue(argDef.type);
                changed = true;
              }
              return argument;
            }

            const name = uniqueName(argument.name.value);
            let value = toVariableValue(argDef.type, argument.value);
            // The Explorer inserts blank values when a field is ticked; if the user
            // filled this argument in before, bring those values back instead.
            const isBlank = JSON.stringify(value) === JSON.stringify(initialValue(argDef.type));
            if (isBlank && owner in remembered) value = remembered[owner];
            values[name] = value;
            definitions.push(definitionFor(name, argDef.type));
            changed = true;
            return { ...argument, value: variableNode(name) };
          });
          return { ...selection, arguments: args };
        });

        return {
          ...operation,
          variableDefinitions: definitions,
          selectionSet: { ...operation.selectionSet, selections },
        };
      },
    });

    // Clear values left in the Variables tab that no operation uses any more.
    const defined = new Set();
    G.visit(newDocument, { VariableDefinition: (d) => { defined.add(d.variable.name.value); } });
    for (const name of Object.keys(currentVariables)) {
      if (!defined.has(name)) {
        remembered[name] = currentVariables[name];
        changed = true;
      }
    }

    snapshot(changed ? newDocument : document);
    if (!changed) return null;

    return {
      query: G.print(newDocument),
      variables: Object.keys(values).length ? JSON.stringify(values, null, 2) : "",
    };
  };
})();
