const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');

const code = fs.readFileSync('ast-engine.js', 'utf8');

// We just append the function and update module.exports
const newFunction = `
function addPageRoute(filePath, pageName, routePath) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let lastImportIndex = -1;
    ast.program.body.forEach((node, index) => {
        if (node.type === 'ImportDeclaration') {
            lastImportIndex = index;
        }
    });

    // Add const PageName = lazy(() => import('./pages/PageName'));
    const lazyDecl = t.variableDeclaration('const', [
        t.variableDeclarator(
            t.identifier(pageName),
            t.callExpression(t.identifier('lazy'), [
                t.arrowFunctionExpression(
                    [],
                    t.callExpression(t.identifier('import'), [
                        t.stringLiteral('./pages/' + pageName)
                    ])
                )
            ])
        )
    ]);
    
    ast.program.body.splice(lastImportIndex + 1, 0, lazyDecl);

    // Find <Routes> and add <Route path={routePath} element={<PageName />} />
    traverse(ast, {
        JSXElement(path) {
            if (path.node.openingElement.name.name === 'Routes') {
                const routeElement = t.jsxElement(
                    t.jsxOpeningElement(t.jsxIdentifier('Route'), [
                        t.jsxAttribute(t.jsxIdentifier('path'), t.stringLiteral(routePath)),
                        t.jsxAttribute(
                            t.jsxIdentifier('element'),
                            t.jsxExpressionContainer(
                                t.jsxElement(
                                    t.jsxOpeningElement(t.jsxIdentifier(pageName), [], true),
                                    null,
                                    [],
                                    true
                                )
                            )
                        )
                    ], true),
                    null,
                    [],
                    true
                );
                
                // Add whitespace formatting for JSX
                path.node.children.push(t.jsxText('\\n          '));
                path.node.children.push(routeElement);
                path.node.children.push(t.jsxText('\\n        '));
            }
        }
    });

    fs.writeFileSync(filePath, generate(ast, {}, code).code);
}
`;

fs.writeFileSync('ast-engine.js', code + newFunction);

let exportsCode = fs.readFileSync('ast-engine.js', 'utf8');
exportsCode = exportsCode.replace('getAstTree\n}', 'getAstTree,\n    addPageRoute\n}');
fs.writeFileSync('ast-engine.js', exportsCode);
