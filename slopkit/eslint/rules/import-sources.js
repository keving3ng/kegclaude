// Every way a file names another module, as one list of visitors: import, export from, import(), require().

function isStringLiteral(node) {
  return node?.type === "Literal" && typeof node.value === "string";
}

function isRequireCall(node) {
  return node.callee.type === "Identifier" && node.callee.name === "require" && isStringLiteral(node.arguments[0]);
}

export function importSourceVisitors(onSource) {
  const fromDeclaration = (node) => {
    if (isStringLiteral(node.source)) {
      onSource(node.source);
    }
  };
  return {
    ImportDeclaration: fromDeclaration,
    ExportNamedDeclaration: fromDeclaration,
    ExportAllDeclaration: fromDeclaration,
    ImportExpression: fromDeclaration,
    TSExternalModuleReference(node) {
      if (isStringLiteral(node.expression)) {
        onSource(node.expression);
      }
    },
    CallExpression(node) {
      if (isRequireCall(node)) {
        onSource(node.arguments[0]);
      }
    },
  };
}
