const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');

/**
 * Parses code to AST, injects `data-ast-id` to all JSX elements, and writes back.
 */
function injectAstIds(filePath) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let modified = false;
    let idCounter = 1;

    traverse(ast, {
        JSXOpeningElement(path) {
            const hasAstId = path.node.attributes.some(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id'
            );
            if (!hasAstId) {
                // Generate a unique ID (e.g. filebasename-counter)
                const fileBase = filePath.split('/').pop().replace(/\.[^/.]+$/, "");
                const newId = `${fileBase}-${idCounter++}-${Date.now().toString().slice(-4)}`;
                path.node.attributes.push(
                    t.jsxAttribute(t.jsxIdentifier('data-ast-id'), t.stringLiteral(newId))
                );
                modified = true;
            }
        }
    });

    if (modified) {
        const output = generate(ast, {}, code);
        fs.writeFileSync(filePath, output.code);
        return true;
    }
    return false;
}

/**
 * Modifies the className of a specific JSX element by its data-ast-id.
 */
function mutateClassName(filePath, astId, newClassName) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let modified = false;

    traverse(ast, {
        JSXOpeningElement(path) {
            const astIdAttr = path.node.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value.value === astId
            );

            if (astIdAttr) {
                // Find className attribute
                let classAttr = path.node.attributes.find(
                    attr => attr.type === 'JSXAttribute' && attr.name.name === 'className'
                );

                if (classAttr) {
                    classAttr.value = t.stringLiteral(newClassName);
                } else {
                    path.node.attributes.push(
                        t.jsxAttribute(t.jsxIdentifier('className'), t.stringLiteral(newClassName))
                    );
                }
                modified = true;
            }
        }
    });

    if (modified) {
        const output = generate(ast, {}, code);
        fs.writeFileSync(filePath, output.code);
        return true;
    }
    throw new Error(`Node with data-ast-id '${astId}' not found in ${filePath}`);
}

/**
 * Modifies the HTML tag (e.g. div -> main) of a specific JSX element by its data-ast-id.
 */
function mutateTag(filePath, astId, newTag) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let modified = false;

    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value.value === astId
            );

            if (astIdAttr) {
                if (t.isJSXIdentifier(path.node.openingElement.name)) {
                    path.node.openingElement.name.name = newTag;
                    if (path.node.closingElement) {
                        path.node.closingElement.name.name = newTag;
                    }
                    modified = true;
                }
                path.stop();
            }
        }
    });

    if (modified) {
        const output = generate(ast, {}, code);
        fs.writeFileSync(filePath, output.code);
        return true;
    }
    throw new Error(`Node with data-ast-id '${astId}' not found in ${filePath}`);
}

/**
 * Modifies an attribute (e.g. src, alt) of a specific JSX element by its data-ast-id.
 */
function mutateAttribute(filePath, astId, attrName, attrValue) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let modified = false;

    traverse(ast, {
        JSXOpeningElement(path) {
            const astIdAttr = path.node.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value.value === astId
            );

            if (astIdAttr) {
                let targetAttr = path.node.attributes.find(
                    attr => attr.type === 'JSXAttribute' && attr.name.name === attrName
                );

                if (targetAttr) {
                    targetAttr.value = t.stringLiteral(attrValue);
                } else {
                    path.node.attributes.push(
                        t.jsxAttribute(t.jsxIdentifier(attrName), t.stringLiteral(attrValue))
                    );
                }
                modified = true;
                path.stop();
            }
        }
    });

    if (modified) {
        const output = generate(ast, {}, code);
        fs.writeFileSync(filePath, output.code);
        return true;
    }
    throw new Error(`Node with data-ast-id '${astId}' not found in ${filePath}`);
}

/**
 * Modifies the inner text content of a specific JSX element by its data-ast-id.
 */
function mutateTextContent(filePath, astId, newText) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let modified = false;

    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value.value === astId
            );

            if (astIdAttr) {
                // Determine if we should parse the new text as JSX or just insert as text node
                // For simplicity and safety, we inject as a JSXText node. 
                // Alternatively, we could parse it if it contains HTML tags.
                let newChildren = [];
                if (newText) {
                    try {
                        const parsedFragment = parser.parseExpression(`<>${newText}</>`, { plugins: ['jsx', 'typescript'] });
                        newChildren = parsedFragment.children;
                    } catch (e) {
                        // If parsing fails (e.g. invalid HTML), fall back to plain text
                        newChildren = [t.jsxText(newText)];
                    }
                }
                path.node.children = newChildren;
                modified = true;
                path.stop();
            }
        }
    });

    if (modified) {
        const output = generate(ast, {}, code);
        fs.writeFileSync(filePath, output.code);
        return true;
    }
    throw new Error(`Node with data-ast-id '${astId}' not found in ${filePath}`);
}


function cleanJsxAndExtractJs(jsxString) {
    let cleanJsx = '';
    let extractedJs = '';
    let index = 0;

    while (index < jsxString.length) {
        if (jsxString.startsWith('{', index)) {
            // Find matching brace
            let braceCount = 1;
            let subIndex = index + 1;
            let inString = null;
            let isEscape = false;
            while (subIndex < jsxString.length && braceCount > 0) {
                const char = jsxString[subIndex];
                if (isEscape) {
                    isEscape = false;
                } else if (char === '\\') {
                    isEscape = true;
                } else if (inString) {
                    if (char === inString) inString = null;
                } else if (char === '"' || char === "'" || char === "`") {
                    inString = char;
                } else if (char === '{') {
                    braceCount++;
                } else if (char === '}') {
                    braceCount--;
                }
                subIndex++;
            }

            if (braceCount === 0) {
                const fullBlock = jsxString.slice(index, subIndex);
                const blockContent = jsxString.slice(index + 1, subIndex - 1);
                
                if (/\b(const|let|var|function)\b/.test(blockContent)) {
                    // Check for nested block like && { ... }
                    const innerBraceMatch = blockContent.match(/^([\s\S]*?&&\s*)\{([\s\S]*)\}\s*$/);
                    if (innerBraceMatch) {
                        const prefix = innerBraceMatch[1];
                        const innerContent = innerBraceMatch[2];
                        if (/\b(const|let|var|function)\b/.test(innerContent)) {
                            extractedJs += '\n' + innerContent + '\n';
                            cleanJsx += '{' + prefix + 'null}';
                            index = subIndex;
                            continue;
                        }
                    }
                    
                    extractedJs += '\n' + blockContent + '\n';
                    cleanJsx += '{null}';
                    index = subIndex;
                    continue;
                }
            }
        }
        cleanJsx += jsxString[index];
        index++;
    }
    return { cleanJsx, extractedJs };
}

function extractExpressionContainers(jsxString) {
    const placeholders = [];
    let s = '';
    let index = 0;

    while (index < jsxString.length) {
        if (jsxString.startsWith('{', index)) {
            let braceCount = 1;
            let subIndex = index + 1;
            let inString = null;
            let isEscape = false;
            while (subIndex < jsxString.length && braceCount > 0) {
                const char = jsxString[subIndex];
                if (isEscape) {
                    isEscape = false;
                } else if (char === '\\') {
                    isEscape = true;
                } else if (inString) {
                    if (char === inString) inString = null;
                } else if (char === '"' || char === "'" || char === "`") {
                    inString = char;
                } else if (char === '{') {
                    braceCount++;
                } else if (char === '}') {
                    braceCount--;
                }
                subIndex++;
            }

            if (braceCount === 0) {
                const block = jsxString.slice(index, subIndex);
                const placeholder = `__EXPR_PLACEHOLDER_${placeholders.length}__`;
                placeholders.push(block);
                s += placeholder;
                index = subIndex;
                continue;
            }
        }
        s += jsxString[index];
        index++;
    }
    return { cleanedJsx: s, placeholders };
}

function restoreExpressionContainers(jsxString, placeholders) {
    let s = jsxString;
    for (let i = 0; i < placeholders.length; i++) {
        const placeholder = `__EXPR_PLACEHOLDER_${i}__`;
        s = s.replace(placeholder, placeholders[i]);
    }
    return s;
}

function cleanJsxText(text) {
    const placeholders = [];
    let s = '';
    let index = 0;
    let inString = null;
    let isEscape = false;

    while (index < text.length) {
        const char = text[index];
        
        if (isEscape) {
            isEscape = false;
            s += char;
            index++;
            continue;
        }
        
        if (char === '\\') {
            isEscape = true;
            s += char;
            index++;
            continue;
        }

        if (inString) {
            if (char === inString) {
                inString = null;
            }
            s += char;
            index++;
            continue;
        }

        if (char === '"' || char === "'" || char === "`") {
            inString = char;
            s += char;
            index++;
            continue;
        }

        if (char === '{') {
            let braceCount = 1;
            let subIndex = index + 1;
            let subInString = null;
            let subIsEscape = false;
            while (subIndex < text.length && braceCount > 0) {
                const subChar = text[subIndex];
                if (subIsEscape) {
                    subIsEscape = false;
                    subIndex++;
                } else if (subChar === '\\') {
                    subIsEscape = true;
                    subIndex++;
                } else if (subInString) {
                    if (subChar === subInString) subInString = null;
                    subIndex++;
                } else if (subChar === '"' || subChar === "'" || subChar === "`") {
                    subInString = subChar;
                    subIndex++;
                } else if (subChar === '{') {
                    braceCount++;
                    subIndex++;
                } else if (subChar === '}') {
                    braceCount--;
                    subIndex++;
                } else {
                    subIndex++;
                }
            }

            if (braceCount === 0) {
                const blockContent = text.slice(index + 1, subIndex - 1);
                // Recursively clean the content inside the braces
                const cleanedBlockContent = cleanJsxText(blockContent);
                const placeholder = `__REC_EXPR_PLACEHOLDER_${placeholders.length}__`;
                placeholders.push(`{${cleanedBlockContent}}`);
                s += placeholder;
                index = subIndex;
                continue;
            }
        }
        s += char;
        index++;
    }

    // Now, `s` has all curly brace blocks replaced by placeholders.
    // We can safely clean void tags in `s`.
    
    // Fix unclosed void tags: `<input ...` without `>` or `/>`
    s = s.replace(/(<(?:input|img|br|hr|link|meta)\b[^>]*?)(?=\s*(?:<|$))/gi, '$1 />');

    // Normal void tag closing
    s = s.replace(/<(img|input|br|hr)([^>]*?)(?<!\/)>/g, '<$1$2 />');
    
    // Restore the placeholders
    for (let i = 0; i < placeholders.length; i++) {
        const placeholder = `__REC_EXPR_PLACEHOLDER_${i}__`;
        s = s.replace(placeholder, placeholders[i]);
    }

    return s;
}

function preCleanJsx(jsxString) {
    // 0. Clean comments and void tags recursively first
    jsxString = jsxString.replace(/\{\/\*([\s\S]*?)\*\/(?!\})/g, '{/*$1}');
    jsxString = jsxString.replace(/<!--[\s\S]*?-->/g, '');
    jsxString = jsxString.replace(/<\/(?:input|img|br|hr|link|meta)>/gi, '');
    jsxString = cleanJsxText(jsxString);

    const { jsxPart, trailingJs } = extractTrailingJs(jsxString);
    let s = jsxPart;

    // 1. Auto-fix unclosed JSX comments like {/* comment */
    s = s.replace(/\{\/\*([\s\S]*?)\*\/(?!\})/g, '{/*$1}');
    s = s.replace(/<!--[\s\S]*?-->/g, '');

    // 1.5 Strip invalid closing void tags (e.g. </br> or </input>)
    s = s.replace(/<\/(?:input|img|br|hr|link|meta)>/gi, '');

    // 1.6 Convert HTML comments to JSX comments
    s = s.replace(/<!--([\s\S]*?)-->/g, '{/*$1*/}');

    // 2. Fix mismatched ternary braces: `{cond} ? (` -> `{cond ? (`
    s = s.replace(/(\{[^{}]+?)\}\s*\?\s*\(/g, '$1 ? (');

    // 2.5 Auto-repair missing parentheses in calls to clearInterval or clearTimeout
    s = s.replace(/\b(clearInterval|clearTimeout)\s+([a-zA-Z0-9_$]+)/g, '$1($2)');

    // 2.6 Clean up stray duplicate closing braces/parentheses immediately following a valid closed block
    s = s.replace(/(\})\s*\n\s*[\)\}]+\s*\n/g, '$1\n');

    // 3. Extract statement blocks inside curly braces
    const { cleanJsx, extractedJs } = cleanJsxAndExtractJs(s);
    s = cleanJsx;

    // 3.5 Temporarily extract remaining expression containers
    const { cleanedJsx, placeholders } = extractExpressionContainers(s);
    s = cleanedJsx;

    // 4. Fix unclosed void tags: `<input ...` without `>` or `/>`
    s = s.replace(/(<(?:input|img|br|hr|link|meta)\b[^>]*?)(?=\s*(?:<|$))/gi, '$1 />');

    // 5. Normal cleaning
    s = s.replace(/<(img|input|br|hr)([^>]*?)(?<!\/)>/g, '<$1$2 />');
    s = s.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');
    s = s.replace(/\sstyle=(["'])(.*?)\1/gi, '');
    s = s.replace(/<\/html>|<\/body>/gi, '</div>');
    s = s.replace(/\bclass=/gi, 'className=');
    
    // Normalize data-workflow-id formatting to prevent AST compilation errors
    s = s.replace(/data-workflow-id\s*=\s*\{\s*["']?([a-f0-9-]+)["']?\s*\}/gi, 'data-workflow-id="$1"');
    s = s.replace(/data-workflow-id\s*=\s*["']?([a-f0-9-]+)["']?/gi, 'data-workflow-id="$1"');
    
    // Normalize quote mismatches in attributes (e.g. class='foo" -> class="foo")
    s = s.replace(/\b([a-zA-Z0-9_-]+)\s*=\s*(['"])([^'"]*?)(['"])(?=[>\s])/g, (match, name, q1, val, q2) => {
        return name + '="' + val + '"';
    });
    
    s = s.trim();
    
    // Auto-fix LLM hallucinations where the leading '<' is missing (e.g. `div className="..."`)
    if (!s.startsWith('<') && s.length > 0) {
        s = '<' + s;
    }
    
    // Auto-fix LLM hallucinations where dynamic attributes are not wrapped in braces (e.g. htmlFor=key -> htmlFor={key})
    s = s.replace(/([a-zA-Z0-9_-]+)=(?!__EXPR_PLACEHOLDER_)([a-zA-Z0-9_]+)(?=[>\s])/g, '$1={$2}');

    // 6. Restore expression containers
    s = restoreExpressionContainers(s, placeholders);

    return { cleanedJsxString: s, extractedJs: extractedJs + '\n' + trailingJs };
}

/**
 * Replaces the entire JSX return body of the App component.
 */
function replaceAppJSX(filePath, newJsxString) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    console.log("--- RECEIVED JSX ---");
    console.log(newJsxString);
    console.log("--------------------");

    const { cleanedJsxString, extractedJs } = preCleanJsx(newJsxString);

    let extraAstNodes = [];
    if (extractedJs.trim()) {
        try {
            const parsed = parser.parse(extractedJs, { sourceType: 'module', plugins: ['jsx', 'typescript'] });
            extraAstNodes = parsed.program.body;
        } catch (err) {
            console.error("Failed to parse extracted JS:", err.message);
        }
    }

    let newJsxAst = null;
    try {
        const fileAst = parser.parse(cleanedJsxString, { sourceType: 'module', plugins: ['jsx', 'typescript'] });
        traverse(fileAst, {
            ReturnStatement(path) {
                if (!newJsxAst && path.node.argument && (path.node.argument.type === 'JSXElement' || path.node.argument.type === 'JSXFragment')) {
                    newJsxAst = path.node.argument;
                    path.stop();
                }
            }
        });
        if (!newJsxAst) {
            traverse(fileAst, {
                JSXElement(path) {
                    if (!newJsxAst && (path.parent.type === 'ExpressionStatement' || path.parent.type === 'Program')) {
                        newJsxAst = path.node;
                        path.stop();
                    }
                },
                JSXFragment(path) {
                    if (!newJsxAst && (path.parent.type === 'ExpressionStatement' || path.parent.type === 'Program')) {
                        newJsxAst = path.node;
                        path.stop();
                    }
                }
            });
        }
    } catch (e) {
        console.warn("Failed full file parse, falling back to expression wrap", e.message);
    }

    if (!newJsxAst) {
        let safeJsxString = `<>\n${cleanedJsxString}\n</>`;
        let maxRetries = 10;
        let success = false;
        let lastError = null;
        
        while (maxRetries > 0 && !success) {
            try {
                newJsxAst = parser.parseExpression(`(${safeJsxString})`, {
                    plugins: ['jsx', 'typescript']
                });
                success = true;
            } catch (e) {
                lastError = e;
                if (e.message.includes('Unterminated JSX contents') || e.message.includes('Expected corresponding JSX closing tag')) {
                    safeJsxString = safeJsxString.replace('\n</>', '\n</div>\n</>');
                    maxRetries--;
                } else {
                    break;
                }
            }
        }
        
        if (!success) {
            console.error("Critical Syntax Error during fallback expression parse. JSX may be truncated:", lastError?.message);
            throw new Error(`Failed to parse the modified JSX structure. The AI output might have been truncated. Syntax error: ${lastError?.message}`);
        }
    }

    // Add import statement if motion is used and not imported
    if (newJsxString.includes('<motion.')) {
        let hasMotionImport = false;
        traverse(ast, {
            ImportDeclaration(path) {
                if (path.node.source.value === 'framer-motion') {
                    hasMotionImport = true;
                }
            }
        });
        if (!hasMotionImport) {
            const motionImport = t.importDeclaration(
                [t.importSpecifier(t.identifier('motion'), t.identifier('motion'))],
                t.stringLiteral('framer-motion')
            );
            ast.program.body.unshift(motionImport);
        }
    }

    let modified = false;

    traverse(ast, {
        ExportDefaultDeclaration(path) {
            if (path.node.declaration && path.node.declaration.type === 'FunctionDeclaration') {
                const blockStatement = path.node.declaration.body;
                if (blockStatement && blockStatement.type === 'BlockStatement') {
                    const returnStatement = blockStatement.body.find(stmt => stmt.type === 'ReturnStatement');
                    if (returnStatement) {
                        returnStatement.argument = newJsxAst;
                        if (extraAstNodes.length > 0) {
                            const returnIndex = blockStatement.body.indexOf(returnStatement);
                            blockStatement.body.splice(returnIndex, 0, ...extraAstNodes);
                        }
                        modified = true;
                    }
                }
            }
        }
    });

    if (modified) {
        declareUndefinedVariables(ast);
        let outputCode = generate(ast, {}, code).code;
        fs.writeFileSync(filePath, outputCode);
        
        // After replacing, we must inject AST IDs into the new elements!
        injectAstIds(filePath);
        return true;
    }
    throw new Error(`Could not find App component return statement in ${filePath}`);
}

function moveAstNode(filePath, astId, direction) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, { sourceType: 'module', plugins: ['jsx', 'typescript'] });
    let modified = false;

    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value.value === astId
            );
            if (astIdAttr && path.parent && path.parent.children) {
                const siblings = path.parent.children;
                const myIndex = siblings.indexOf(path.node);
                
                if (direction === 'up') {
                    for (let i = myIndex - 1; i >= 0; i--) {
                        if (siblings[i].type === 'JSXElement') {
                            const temp = siblings[i];
                            siblings[i] = siblings[myIndex];
                            siblings[myIndex] = temp;
                            modified = true;
                            break;
                        }
                    }
                } else if (direction === 'down') {
                    for (let i = myIndex + 1; i < siblings.length; i++) {
                        if (siblings[i].type === 'JSXElement') {
                            const temp = siblings[i];
                            siblings[i] = siblings[myIndex];
                            siblings[myIndex] = temp;
                            modified = true;
                            break;
                        }
                    }
                }
                if (modified) path.stop();
            }
        }
    });

    if (modified) {
        fs.writeFileSync(filePath, generate(ast, {}, code).code);
        return true;
    }
    return false;
}


function reorderAstNodes(filePath, sourceAstId, targetAstId) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, { sourceType: 'module', plugins: ['jsx', 'typescript'] });
    let modified = false;

    let sourceNodePath = null;
    let targetNodePath = null;

    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id'
            );
            if (astIdAttr) {
                if (astIdAttr.value.value === sourceAstId) sourceNodePath = path;
                if (astIdAttr.value.value === targetAstId) targetNodePath = path;
            }
        }
    });

    if (sourceNodePath && targetNodePath && sourceNodePath.parent === targetNodePath.parent) {
        const siblings = sourceNodePath.parent.children;
        const sourceIndex = siblings.indexOf(sourceNodePath.node);
        // Remove source from its current position
        siblings.splice(sourceIndex, 1);
        
        // Find target index after removal
        const targetIndex = siblings.indexOf(targetNodePath.node);
        // Insert source before target
        siblings.splice(targetIndex, 0, sourceNodePath.node);
        
        modified = true;
    }

    if (modified) {
        fs.writeFileSync(filePath, generate(ast, {}, code).code);
        return true;
    }
    return false;
}


function deleteAstNode(filePath, astId) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, { sourceType: 'module', plugins: ['jsx', 'typescript'] });
    let modified = false;

    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value.value === astId
            );
            if (astIdAttr) {
                path.remove();
                modified = true;
                path.stop();
            }
        }
    });

    if (modified) {
        fs.writeFileSync(filePath, generate(ast, {}, code).code);
        return true;
    }
    return false;
}


function duplicateAstNode(filePath, astId) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, { sourceType: 'module', plugins: ['jsx', 'typescript'] });
    let modified = false;

    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value.value === astId
            );
            if (astIdAttr && path.parent && path.parent.children) {
                const clone = t.cloneNode(path.node, true);
                
                const walk = (node) => {
                    if (node && node.type === 'JSXElement') {
                        node.openingElement.attributes = node.openingElement.attributes.filter(
                            attr => !(attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id')
                        );
                        if (node.children) {
                            node.children.forEach(walk);
                        }
                    }
                };
                walk(clone);

                const siblings = path.parent.children;
                const myIndex = siblings.indexOf(path.node);
                siblings.splice(myIndex + 1, 0, clone);
                modified = true;
                path.stop();
            }
        }
    });

    if (modified) {
        fs.writeFileSync(filePath, generate(ast, {}, code).code);
        injectAstIds(filePath); 
        return true;
    }
    return false;
}

function injectComponentSubtree(filePath, componentCode, targetAstId, position = 'after', sectionName = null) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    const { cleanedJsxString, extractedJs } = preCleanJsx(componentCode);

    let extraAstNodes = [];
    if (extractedJs.trim()) {
        try {
            const parsed = parser.parse(extractedJs, { sourceType: 'module', plugins: ['jsx', 'typescript'] });
            extraAstNodes = parsed.program.body;
        } catch (err) {
            console.error("Failed to parse extracted JS:", err.message);
        }
    }

    // Parse the new JSX string into an AST node
    const safeJsxString = `<>\n${cleanedJsxString}\n</>`;
    let newJsxAst = null;
    try {
        newJsxAst = parser.parseExpression(`(${safeJsxString})`, {
            plugins: ['jsx', 'typescript']
        });
    } catch (e) {
        // Fallback: If it fails, the LLM might have hallucinated imports or export default function.
        try {
            const fallbackAst = parser.parse(cleanedJsxString, { sourceType: 'module', plugins: ['jsx', 'typescript'] });
            let extractedJsxStr = null;
            traverse(fallbackAst, {
                ReturnStatement(path) {
                    if (path.node.argument) {
                        const generator = require('@babel/generator').default;
                        extractedJsxStr = generator(path.node.argument).code;
                        path.stop();
                    }
                }
            });
            if (extractedJsxStr) {
                newJsxAst = parser.parseExpression(`(<>\n${extractedJsxStr}\n</>)`, { plugins: ['jsx', 'typescript'] });
            } else {
                throw new Error("No return statement found in fallback parse.");
            }
        } catch(fallbackErr) {
            console.error("Syntax Error during component injection parse:", e.message);
            throw new Error(`Failed to parse injected component. Syntax error: ${e.message}`);
        }
    }

    // Extract the children of the Fragment
    const newNodes = newJsxAst.children.filter(node => node.type === 'JSXElement' || node.type === 'JSXText');

    if (sectionName) {
        const rootElement = newNodes.find(node => node.type === 'JSXElement');
        if (rootElement && rootElement.openingElement) {
            const formattedSection = String(sectionName).replace(/\s+Sections\//i, ' · ').replace(/\//g, ' · ');
            const existingSec = rootElement.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-section'
            );
            if (!existingSec) {
                rootElement.openingElement.attributes.push(
                    t.jsxAttribute(t.jsxIdentifier('data-section'), t.stringLiteral(formattedSection))
                );
            }
        }
    }

    // Add import statement if motion is used and not imported
    if (componentCode.includes('<motion.')) {
        let hasMotionImport = false;
        traverse(ast, {
            ImportDeclaration(path) {
                if (path.node.source.value === 'framer-motion') {
                    hasMotionImport = true;
                }
            }
        });
        if (!hasMotionImport) {
            const motionImport = t.importDeclaration(
                [t.importSpecifier(t.identifier('motion'), t.identifier('motion'))],
                t.stringLiteral('framer-motion')
            );
            ast.program.body.unshift(motionImport);
        }
    }

    let modified = false;

    if (targetAstId) {
        traverse(ast, {
            JSXElement(path) {
                const astIdAttr = path.node.openingElement.attributes.find(
                    attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value && attr.value.value === targetAstId
                );
                if (astIdAttr) {
                    if (position === 'inside') {
                        if (!path.node.closingElement) {
                            // Cannot append inside self-closing tag, fall back to after
                            const siblings = path.parent.children;
                            if (siblings) {
                                const myIndex = siblings.indexOf(path.node);
                                siblings.splice(myIndex + 1, 0, ...newNodes);
                                modified = true;
                                path.stop();
                            }
                        } else {
                            if (!path.node.children) path.node.children = [];
                            path.node.children.push(...newNodes);
                            modified = true;
                            path.stop();
                        }
                    } else {
                        const siblings = path.parent.children;
                        if (siblings) {
                            const myIndex = siblings.indexOf(path.node);
                            siblings.splice(myIndex + 1, 0, ...newNodes);
                            modified = true;
                            path.stop();
                        }
                    }
                }
            }
        });
    }

    if (!modified) {
        // Fallback 1: Try to inject inside <main> element
        traverse(ast, {
            JSXElement(path) {
                if (path.node.openingElement.name && path.node.openingElement.name.name === 'main') {
                    if (!path.node.children) path.node.children = [];
                    path.node.children.push(...newNodes);
                    modified = true;
                    path.stop();
                }
            }
        });

        if (!modified) {
            traverse(ast, {
                ReturnStatement(path) {
                    // Only consider top-level return statements inside a Function (the component)
                    if (path.getFunctionParent() && path.getFunctionParent().parent.type === 'ExportDefaultDeclaration') {
                        if (path.node.argument) {
                            if (path.node.argument.type === 'JSXElement' || path.node.argument.type === 'JSXFragment') {
                                if (!path.node.argument.children) path.node.argument.children = [];
                                path.node.argument.children.push(...newNodes);
                                modified = true;
                                path.stop();
                            }
                        }
                    }
                }
            });
        }
        
        // If still not modified, just try any top-level JSX return
        if (!modified) {
            traverse(ast, {
                ReturnStatement(path) {
                    if (path.getFunctionParent() && path.node.argument) {
                        if (path.node.argument.type === 'JSXElement' || path.node.argument.type === 'JSXFragment') {
                            if (!path.node.argument.children) path.node.argument.children = [];
                            path.node.argument.children.push(...newNodes);
                            modified = true;
                            path.stop();
                        }
                    }
                }
            });
        }
    }

    if (modified) {
        // Cleanup empty state placeholders if we successfully injected a component
        traverse(ast, {
            JSXElement(path) {
                const astIdAttr = path.node.openingElement.attributes.find(
                    attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value && attr.value.value.endsWith('-empty')
                );
                if (astIdAttr) {
                    path.remove();
                }
            }
        });

        // Insert the extracted JS nodes before the main ReturnStatement of the default export
        traverse(ast, {
            ExportDefaultDeclaration(path) {
                if (path.node.declaration && path.node.declaration.type === 'FunctionDeclaration') {
                    const blockStatement = path.node.declaration.body;
                    if (blockStatement && blockStatement.type === 'BlockStatement') {
                        const returnStatement = blockStatement.body.find(stmt => stmt.type === 'ReturnStatement');
                        if (returnStatement && extraAstNodes.length > 0) {
                            const returnIndex = blockStatement.body.indexOf(returnStatement);
                            blockStatement.body.splice(returnIndex, 0, ...extraAstNodes);
                        }
                    }
                }
            }
        });

        declareUndefinedVariables(ast);
        let outputCode = generate(ast, {}, code).code;
        fs.writeFileSync(filePath, outputCode);
        
        // After replacing, we must inject AST IDs into the new elements!
        injectAstIds(filePath);
        return true;
    }
    throw new Error(`Could not find a valid container in ${filePath} to inject the component subtree.`);
}

/**
 * Returns a JSON tree of the AST DOM hierarchy.
 */
function getAstTree(filePath) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let appReturnStatement = null;

    traverse(ast, {
        ExportDefaultDeclaration(path) {
            if (path.node.declaration && path.node.declaration.type === 'FunctionDeclaration') {
                const blockStatement = path.node.declaration.body;
                if (blockStatement && blockStatement.type === 'BlockStatement') {
                    const retStmt = blockStatement.body.find(stmt => stmt.type === 'ReturnStatement');
                    if (retStmt && retStmt.argument) {
                        appReturnStatement = retStmt;
                    }
                }
            }
        }
    });

    if (!appReturnStatement || !appReturnStatement.argument) return null;

    function buildNodeTree(node) {
        if (!node) return null;
        if (node.type === 'JSXElement') {
            const astIdAttr = node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id'
            );
            const astId = astIdAttr && astIdAttr.value ? astIdAttr.value.value : null;

            const ariaLabelAttr = node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'aria-label'
            );
            const displayName = ariaLabelAttr && ariaLabelAttr.value ? ariaLabelAttr.value.value : null;

            const sectionAttr = node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-section'
            );
            const sectionName = sectionAttr && sectionAttr.value ? sectionAttr.value.value : null;

            let textContent = null;
            if (node.children) {
                for (const c of node.children) {
                    if (c.type === 'JSXText' && c.value && c.value.trim()) {
                        textContent = c.value.trim();
                        break;
                    }
                }
            }

            const classAttr = node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'className'
            );
            const className = classAttr && classAttr.value ? classAttr.value.value : null;

            const tagName = typeof node.openingElement.name.name === 'string' ? node.openingElement.name.name : 'Component';
            const children = [];

            if (node.children) {
                for (const child of node.children) {
                    const childNode = buildNodeTree(child);
                    if (childNode) {
                        if (Array.isArray(childNode)) {
                            children.push(...childNode);
                        } else {
                            children.push(childNode);
                        }
                    }
                }
            }
            return { astId, tagName, displayName, sectionName, textContent, className, children };
        } else if (node.type === 'JSXFragment') {
             const children = [];
             if (node.children) {
                 for (const child of node.children) {
                     const childNode = buildNodeTree(child);
                     if (childNode) {
                         if (Array.isArray(childNode)) {
                             children.push(...childNode);
                         } else {
                             children.push(childNode);
                         }
                     }
                 }
             }
             return children;
        } else if (node.type === 'JSXExpressionContainer') {
            let foundNodes = [];
            if (node.expression.type === 'CallExpression' && 
                node.expression.callee.property && 
                node.expression.callee.property.name === 'map') {
                const mapArg = node.expression.arguments[0];
                if (mapArg && (mapArg.type === 'ArrowFunctionExpression' || mapArg.type === 'FunctionExpression')) {
                    if (mapArg.body.type === 'JSXElement') {
                        const child = buildNodeTree(mapArg.body);
                        if (child) foundNodes.push(child);
                    } else if (mapArg.body.type === 'BlockStatement') {
                        const retStmt = mapArg.body.body.find(s => s.type === 'ReturnStatement');
                        if (retStmt && retStmt.argument && retStmt.argument.type === 'JSXElement') {
                            const child = buildNodeTree(retStmt.argument);
                            if (child) foundNodes.push(child);
                        }
                    }
                }
            } else if (node.expression.type === 'LogicalExpression' && node.expression.operator === '&&') {
                if (node.expression.right.type === 'JSXElement') {
                    const child = buildNodeTree(node.expression.right);
                    if (child) foundNodes.push(child);
                }
            } else if (node.expression.type === 'ConditionalExpression') {
                if (node.expression.consequent.type === 'JSXElement') {
                    const child = buildNodeTree(node.expression.consequent);
                    if (child) foundNodes.push(child);
                }
                if (node.expression.alternate.type === 'JSXElement') {
                    const child = buildNodeTree(node.expression.alternate);
                    if (child) foundNodes.push(child);
                }
            }
            return foundNodes.length > 0 ? foundNodes : null;
        }
        return null;
    }

    const tree = buildNodeTree(appReturnStatement.argument);
    return Array.isArray(tree) ? { astId: 'root', tagName: 'fragment', children: tree } : tree;
}

function addStateVariable(filePath, varName, initialValue) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let modified = false;
    let hasReactImport = false;
    let hasUseState = false;

    // Check imports
    ast.program.body.forEach(node => {
        if (node.type === 'ImportDeclaration' && node.source.value === 'react') {
            hasReactImport = true;
            if (node.specifiers.some(s => s.type === 'ImportSpecifier' && s.imported.name === 'useState')) {
                hasUseState = true;
            } else {
                node.specifiers.push(t.importSpecifier(t.identifier('useState'), t.identifier('useState')));
                hasUseState = true;
                modified = true;
            }
        }
    });

    if (!hasReactImport) {
        ast.program.body.unshift(
            t.importDeclaration(
                [t.importSpecifier(t.identifier('useState'), t.identifier('useState'))],
                t.stringLiteral('react')
            )
        );
        modified = true;
    }

    // Find default export function
    traverse(ast, {
        ExportDefaultDeclaration(path) {
            if (path.node.declaration.type === 'FunctionDeclaration') {
                const body = path.node.declaration.body.body;
                
                let initExpr;
                try {
                    initExpr = parser.parseExpression(initialValue);
                } catch(e) {
                    initExpr = t.stringLiteral(initialValue);
                }

                const stateDecl = t.variableDeclaration('const', [
                    t.variableDeclarator(
                        t.arrayPattern([
                            t.identifier(varName),
                            t.identifier(`set${varName.charAt(0).toUpperCase() + varName.slice(1)}`)
                        ]),
                        t.callExpression(t.identifier('useState'), [initExpr])
                    )
                ]);

                // Avoid duplicate definitions
                const exists = body.some(n => 
                    n.type === 'VariableDeclaration' && 
                    n.declarations[0].id.type === 'ArrayPattern' &&
                    n.declarations[0].id.elements[0].name === varName
                );

                if (!exists) {
                    body.unshift(stateDecl);
                    modified = true;
                }
                path.stop();
            }
        }
    });

    if (modified) {
        fs.writeFileSync(filePath, generate(ast, {}, code).code);
        return true;
    }
    return false;
}


function bindData(filePath, astId, propName, expressionStr) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let modified = false;

    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id' && attr.value.value === astId
            );

            if (astIdAttr) {
                const expressionAst = parser.parseExpression(expressionStr);

                if (propName === 'children') {
                    // Replace children with JSXExpressionContainer
                    path.node.children = [t.jsxExpressionContainer(expressionAst)];
                    modified = true;
                } else {
                    // Replace or add attribute
                    let targetAttr = path.node.openingElement.attributes.find(
                        attr => attr.type === 'JSXAttribute' && attr.name.name === propName
                    );

                    if (targetAttr) {
                        targetAttr.value = t.jsxExpressionContainer(expressionAst);
                    } else {
                        path.node.openingElement.attributes.push(
                            t.jsxAttribute(t.jsxIdentifier(propName), t.jsxExpressionContainer(expressionAst))
                        );
                    }
                    modified = true;
                }
                path.stop();
            }
        }
    });

    if (modified) {
        fs.writeFileSync(filePath, generate(ast, {}, code).code);
        return true;
    }
    return false;
}


function getAstTextNodes(filePath) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    const textNodes = [];

    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(
                attr => attr.type === 'JSXAttribute' && attr.name.name === 'data-ast-id'
            );
            if (astIdAttr && astIdAttr.value) {
                const astId = astIdAttr.value.value;
                const tagName = typeof path.node.openingElement.name.name === 'string' ? path.node.openingElement.name.name : 'Component';
                
                let textContent = '';
                if (path.node.children) {
                    for (const child of path.node.children) {
                        if (child.type === 'JSXText') {
                            textContent += child.value;
                        } else if (child.type === 'JSXExpressionContainer' && child.expression.type === 'StringLiteral') {
                            textContent += child.expression.value;
                        }
                    }
                }
                
                textContent = textContent.replace(/\s+/g, ' ').trim();
                if (textContent.length > 0) {
                    textNodes.push({
                        astId,
                        tagName,
                        text: textContent
                    });
                }
            }
        }
    });

    return textNodes;
}

function injectStructuredBlocks(filePath, targetAstId, blocks) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let targetPath = null;

    if (targetAstId && targetAstId.includes('-')) {
        traverse(ast, {
            JSXElement(path) {
                const astIdAttr = path.node.openingElement.attributes.find(attr => attr.name && attr.name.name === 'data-ast-id');
                if (astIdAttr && astIdAttr.value && astIdAttr.value.value === targetAstId) {
                    targetPath = path;
                    path.stop();
                }
            }
        });
    }

    if (!targetPath && blocks.heading) {
        const intentKeywords = blocks.heading.toLowerCase().split(' ').filter(kw => kw.length > 3);
        let potentialTargets = [];
        
        traverse(ast, {
            JSXElement(path) {
                const name = path.node.openingElement.name?.name;
                if (name === 'section' || name === 'div') {
                    let hasKeyword = false;
                    path.traverse({
                        JSXText(textPath) {
                            const val = textPath.node.value.toLowerCase();
                            for (const kw of intentKeywords) {
                                if (val.includes(kw)) hasKeyword = true;
                            }
                        }
                    });
                    if (hasKeyword) {
                        potentialTargets.push(path);
                    }
                }
            }
        });
        
        if (potentialTargets.length > 0) {
            targetPath = potentialTargets[0]; // Pick the outermost match
        }
    }

    if (!targetPath) {
        // Fallback: Pick the very first <section> to update, rather than appending
        traverse(ast, {
            JSXElement(path) {
                const name = path.node.openingElement.name?.name;
                if (name === 'section') {
                    targetPath = path;
                    path.stop();
                }
            }
        });
    }

    // If STILL no targetPath (e.g. no sections at all), pick the first child of the root component
    if (!targetPath) {
        let rootPath = null;
        traverse(ast, {
            ReturnStatement(path) {
                path.traverse({
                    JSXElement(jsxPath) {
                        if (!rootPath) rootPath = jsxPath;
                        jsxPath.stop(); 
                    }
                });
            }
        });
        
        if (rootPath) {
            const firstChildNode = rootPath.node.children.find(c => c.type === 'JSXElement');
            if (firstChildNode) {
                rootPath.traverse({
                    JSXElement(childPath) {
                        if (childPath.node === firstChildNode) {
                            targetPath = childPath;
                            childPath.stop();
                        }
                    }
                });
            } else {
                targetPath = rootPath;
            }
        }
    }

    let modified = false;

    if (targetPath) {
        let hIdx = 0;
        let pNodes = [];
        
        targetPath.traverse({
            JSXElement(p) {
                const name = p.node.openingElement.name?.name;
                if (['h1', 'h2', 'h3', 'h4', 'h5'].includes(name)) {
                    if (hIdx === 0 && blocks.heading) {
                        p.node.children = [t.jsxText(blocks.heading)];
                        modified = true;
                    } else if (hIdx === 1 && blocks.subheading) {
                        p.node.children = [t.jsxText(blocks.subheading)];
                        modified = true;
                    }
                    hIdx++;
                } else if (name === 'p') {
                    pNodes.push(p);
                } else if (name === 'button' && blocks.call_to_action) {
                    p.node.children = [t.jsxText(blocks.call_to_action)];
                    modified = true;
                }
            }
        });

        if (blocks.body_text) {
            if (pNodes.length > 0) {
                pNodes[0].node.children = [t.jsxText(blocks.body_text)];
                modified = true;
            } else {
                targetPath.node.children.push(
                    t.jsxElement(
                        t.jsxOpeningElement(t.jsxIdentifier('p'), [t.jsxAttribute(t.jsxIdentifier('className'), t.stringLiteral('text-lg text-slate-600 leading-relaxed mt-4'))], false),
                        t.jsxClosingElement(t.jsxIdentifier('p')),
                        [t.jsxText(blocks.body_text)]
                    )
                );
                modified = true;
            }
        }
    }

    if (modified) {
        let outputCode = generate(ast, {}, code).code;
        fs.writeFileSync(filePath, outputCode);
        injectAstIds(filePath);
        return true;
    }
    return false;
}

function jsonToJsx(node) {
    if (typeof node === 'string') {
        return node;
    }
    if (!node || !node.type) {
        return '';
    }
    
    // Default to div if invalid or not specified
    let type = node.type.toLowerCase();
    const validTags = [
        'div', 'section', 'main', 'header', 'footer', 'nav',
        'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
        'p', 'span', 'a', 'button', 'img',
        'ul', 'ol', 'li',
        'article', 'aside', 'figure', 'figcaption',
        'form', 'input', 'label', 'textarea', 'select', 'option',
        'motiondiv', 'motionsection'
    ];
    if (!validTags.includes(type)) {
        type = 'div';
    }

    let isMotion = false;
    let motionConfig = null;
    let propsString = '';
    let textContent = node.content || '';

    // Standardize MotionDiv / MotionSection to div/section with motion properties
    if (type === 'motiondiv') {
        type = 'div';
        isMotion = true;
    } else if (type === 'motionsection') {
        type = 'section';
        isMotion = true;
    }

    if (node.props) {
        // Check for data-motion markers
        if (node.props['data-motion'] || node.props['motion']) {
            isMotion = true;
            motionConfig = node.props['data-motion-config'] || node.props['motion'];
        }

        for (const [key, value] of Object.entries(node.props)) {
            if (key === 'content') {
                if (!textContent) textContent = value;
                continue; // don't output content as an HTML attribute
            }
            if (key === 'children' && typeof value === 'string') {
                if (!textContent) textContent = value;
                continue; 
            }
            if (key === 'data-motion-config' || key === 'motion') {
                continue; // output explicitly as React props
            }
            // Very basic sanitation to prevent quote breaking
            if (typeof value === 'string') {
                if (key.startsWith('on') || value.includes('=>')) {
                    propsString += ` ${key}={${value}}`;
                } else {
                    const safeValue = value.replace(/"/g, "'");
                    propsString += ` ${key}="${safeValue}"`;
                }
            }
        }
    }

    if (node.id) {
        propsString += ` id="${node.id}"`;
    }

    // Convert tag name for motion elements
    let tag = type;
    if (isMotion) {
        tag = `motion.${type}`;
        if (motionConfig) {
            // Serialize motion props as JSX expressions (e.g. initial={{ opacity: 0 }})
            for (const [mKey, mVal] of Object.entries(motionConfig)) {
                propsString += ` ${mKey}={${JSON.stringify(mVal)}}`;
            }
        }
    }

    // Void elements
    if (['img', 'input', 'br', 'hr'].includes(type)) {
        return `<${tag}${propsString} />`;
    }

    let childrenString = '';
    if (textContent) {
        // Sanitize text content for JSX safety
        // Curly braces and angle brackets must be escaped or wrapped
        let safeText = String(textContent)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;');
        // Wrap in expression container if it contains non-ASCII (emojis, special chars)
        // to prevent JSX parser from choking
        if (/[^\x00-\x7F]/.test(safeText) || safeText.includes('{') || safeText.includes('}')) {
            childrenString += `{"${safeText.replace(/"/g, '\\"').replace(/\n/g, '\\n')}"}`;
        } else {
            childrenString += safeText;
        }
    }
    
    if (node.children && Array.isArray(node.children)) {
        childrenString += node.children.map(child => jsonToJsx(child)).join('\n');
    }

    return `<${tag}${propsString}>\n${childrenString}\n</${tag}>`;
}

function injectCanvasNodes(filePath, targetAstId, jsonPayload) {
    const jsxString = jsonToJsx(jsonPayload);
    if (!jsxString) return false;
    
    // We can reuse the existing replaceAppJSX or injectComponentSubtree
    if (!targetAstId) {
        return replaceAppJSX(filePath, jsxString);
    } else {
        return injectComponentSubtree(filePath, jsxString, targetAstId, 'inside');
    }
}

module.exports = {
    injectAstIds,
    mutateClassName,
    mutateTag,
    mutateAttribute,
    replaceAppJSX,
    moveAstNode,
    reorderAstNodes,
    deleteAstNode,
    duplicateAstNode,
    injectComponentSubtree,
    getAstTree,
    addPageRoute,
    removePageRoute,
    addStateVariable,
    getStateVariables,
    bindData,
    mutateTextContent,
    getAstTextNodes,
    injectStructuredBlocks,
    getNodeJsx,
    replaceNodeJsx,
    injectCanvasNodes
};

function removePageRoute(filePath, pageName) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let modified = false;

    // 1. Remove the import (lazy declaration or standard import)
    const newBody = ast.program.body.filter(node => {
        if (node.type === 'VariableDeclaration' && node.declarations?.[0]?.id?.name === pageName) {
            modified = true;
            return false;
        }
        if (node.type === 'ImportDeclaration') {
            const specifier = node.specifiers.find(spec => spec.local?.name === pageName);
            if (specifier) {
                modified = true;
                return false; // remove the whole import statement
            }
        }
        return true;
    });
    ast.program.body = newBody;

    // 2. Find <Routes> and remove <Route path={...} element={<PageName />} />
    traverse(ast, {
        JSXElement(path) {
            if (path.node.openingElement.name.name === 'Routes') {
                path.node.children = path.node.children.filter(child => {
                    if (child.type === 'JSXElement' && child.openingElement.name.name === 'Route') {
                        const elementAttr = child.openingElement.attributes.find(a => a.name?.name === 'element');
                        if (elementAttr && elementAttr.value?.type === 'JSXExpressionContainer') {
                            const expression = elementAttr.value.expression;
                            let compName = null;
                            if (expression.type === 'JSXElement') {
                                compName = expression.openingElement.name?.name;
                            } else if (expression.type === 'Identifier') {
                                compName = expression.name;
                            }
                            if (compName === pageName) {
                                modified = true;
                                return false; // filter out this Route
                            }
                        }
                    }
                    return true;
                });
            }
        }
    });

    if (modified) {
        fs.writeFileSync(filePath, generate(ast, {}, code).code);
    }
}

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

    const importDecl = t.importDeclaration(
        [t.importDefaultSpecifier(t.identifier(pageName))],
        t.stringLiteral('./pages/' + pageName)
    );
    ast.program.body.splice(lastImportIndex + 1, 0, importDecl);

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
                path.node.children.push(t.jsxText('\n          '));
                path.node.children.push(routeElement);
                path.node.children.push(t.jsxText('\n        '));
            }
        }
    });

    fs.writeFileSync(filePath, generate(ast, {}, code).code);
}

function declareUndefinedVariables(ast) {
    const undefinedReferencedIds = new Set();
    traverse(ast, {
        Identifier(p) {
            if (p.isReferencedIdentifier()) {
                const name = p.node.name;
                const isGlobal = ['window', 'document', 'console', 'Math', 'Date', 'JSON', 'Object', 'Array', 'String', 'Number', 'Boolean', 'RegExp', 'Map', 'Set', 'Promise', 'Error', 'setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'React', 'useState', 'useEffect', 'useContext', 'useRef', 'useMemo', 'useCallback', 'useAgent', 'lead', 'index', 'i', 'item', 'key'].includes(name);
                if (!isGlobal && !p.scope.hasBinding(name)) {
                    undefinedReferencedIds.add(name);
                }
            }
        }
    });

    if (undefinedReferencedIds.size > 0) {
        const declarations = [];
        undefinedReferencedIds.forEach(name => {
            const isFunction = name.startsWith('handle') || name.startsWith('on') || name.endsWith('Submit') || name.endsWith('Click') || name.endsWith('Change') || name === 'clearedForm' || name === 'showProcessing' || name === 'mockEmail';
            if (isFunction) {
                const declCode = `const ${name} = (e) => { if (e && e.preventDefault) e.preventDefault(); console.log('[Finch Auto-Stub] Function ${name} executed'); };`;
                const parsed = parser.parse(declCode, { sourceType: 'module' });
                declarations.push(parsed.program.body[0]);
            } else {
                let initVal = "''";
                if (name.endsWith('s') || name.toLowerCase().includes('submissions') || name.toLowerCase().includes('leads') || name.toLowerCase().includes('list')) {
                    initVal = "[]";
                } else if (name.startsWith('show') || name.startsWith('is') || name.startsWith('has') || name.startsWith('can') || name === 'submitted' || name.endsWith('Flag')) {
                    initVal = "false";
                }
                const declCode = `const [${name}, set${name.charAt(0).toUpperCase() + name.slice(1)}] = useState(${initVal});`;
                const parsed = parser.parse(declCode, { sourceType: 'module' });
                declarations.push(parsed.program.body[0]);
            }
        });

        if (declarations.length > 0) {
            const needsUseState = declarations.some(d => {
                return d.declarations[0].init && d.declarations[0].init.type === 'CallExpression' && d.declarations[0].init.callee.name === 'useState';
            });

            if (needsUseState) {
                let hasReactImport = false;
                let hasUseState = false;
                ast.program.body.forEach(node => {
                    if (node.type === 'ImportDeclaration' && node.source.value === 'react') {
                        hasReactImport = true;
                        if (node.specifiers.some(s => s.type === 'ImportSpecifier' && s.imported.name === 'useState')) {
                            hasUseState = true;
                        } else {
                            node.specifiers.push(t.importSpecifier(t.identifier('useState'), t.identifier('useState')));
                        }
                    }
                });
                if (!hasReactImport) {
                    ast.program.body.unshift(
                        t.importDeclaration(
                            [t.importSpecifier(t.identifier('useState'), t.identifier('useState'))],
                            t.stringLiteral('react')
                        )
                    );
                }
            }

            traverse(ast, {
                ExportDefaultDeclaration(path) {
                    if (path.node.declaration.type === 'FunctionDeclaration') {
                        const body = path.node.declaration.body.body;
                        body.unshift(...declarations);
                        path.stop();
                    }
                }
            });
        }
    }
}

function extractTrailingJs(jsxString) {
    let s = jsxString.trim();
    // Match the root tag name (e.g. <div or <section or <>)
    const rootTagMatch = s.match(/^<([a-zA-Z0-9_-]+)/);
    let closingTag = '</div>'; // Default fallback
    if (rootTagMatch) {
        closingTag = `</${rootTagMatch[1]}>`;
    } else if (s.startsWith('<')) {
        closingTag = '</>';
    }

    const lastCloseIdx = s.lastIndexOf(closingTag);
    if (lastCloseIdx !== -1) {
        const cutIdx = lastCloseIdx + closingTag.length;
        const jsxPart = s.slice(0, cutIdx);
        const trailingPart = s.slice(cutIdx).trim();
        if (trailingPart && (/\b(function|const|let|var)\b/.test(trailingPart) || trailingPart.includes('/*') || trailingPart.includes('//'))) {
            return { jsxPart, trailingJs: trailingPart };
        }
    }
    
    // Check for standard fallbacks if specific tag matching fails
    for (const tag of ['</div>', '</>']) {
        const lastIdx = s.lastIndexOf(tag);
        if (lastIdx !== -1) {
            const cutIdx = lastIdx + tag.length;
            const jsxPart = s.slice(0, cutIdx);
            const trailingPart = s.slice(cutIdx).trim();
            if (trailingPart && (/\b(function|const|let|var)\b/.test(trailingPart) || trailingPart.includes('/*') || trailingPart.includes('//'))) {
                return { jsxPart, trailingJs: trailingPart };
            }
        }
    }

    return { jsxPart: jsxString, trailingJs: '' };
}

function getNodeJsx(filePath, targetAstId) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let targetPath = null;
    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(attr => attr.name && attr.name.name === 'data-ast-id');
            if (astIdAttr && astIdAttr.value && astIdAttr.value.value === targetAstId) {
                targetPath = path;
                path.stop();
            }
        }
    });

    if (targetPath) {
        return generate(targetPath.node).code;
    }
    
    // Fallbacks if targetAstId not found
    traverse(ast, {
        JSXElement(path) {
            const name = path.node.openingElement.name?.name;
            if (name === 'section') {
                targetPath = path;
                path.stop();
            }
        }
    });
    if (targetPath) return generate(targetPath.node).code;

    traverse(ast, {
        ReturnStatement(path) {
            path.traverse({
                JSXElement(jsxPath) {
                    if (!targetPath) targetPath = jsxPath;
                    jsxPath.stop(); 
                }
            });
        }
    });
    if (targetPath) {
        const firstChildNode = targetPath.node.children.find(c => c.type === 'JSXElement');
        if (firstChildNode) {
            let childP = null;
            targetPath.traverse({
                JSXElement(childPath) {
                    if (childPath.node === firstChildNode && !childP) childP = childPath;
                }
            });
            if (childP) return generate(childP.node).code;
        }
        return generate(targetPath.node).code;
    }
    
    return null;
}

function replaceNodeJsx(filePath, targetAstId, newJsx) {
    const code = fs.readFileSync(filePath, 'utf-8');
    const ast = parser.parse(code, {
        sourceType: 'module',
        plugins: ['jsx', 'typescript']
    });

    let targetPath = null;
    traverse(ast, {
        JSXElement(path) {
            const astIdAttr = path.node.openingElement.attributes.find(attr => attr.name && attr.name.name === 'data-ast-id');
            if (astIdAttr && astIdAttr.value && astIdAttr.value.value === targetAstId) {
                targetPath = path;
                path.stop();
            }
        }
    });

    if (!targetPath) {
        // Fallbacks if targetAstId not found
        traverse(ast, {
            JSXElement(path) {
                const name = path.node.openingElement.name?.name;
                if (name === 'section') {
                    targetPath = path;
                    path.stop();
                }
            }
        });
    }

    if (!targetPath) {
        traverse(ast, {
            ReturnStatement(path) {
                path.traverse({
                    JSXElement(jsxPath) {
                        if (!targetPath) targetPath = jsxPath;
                        jsxPath.stop(); 
                    }
                });
            }
        });
        if (targetPath) {
            const firstChildNode = targetPath.node.children.find(c => c.type === 'JSXElement');
            if (firstChildNode) {
                let childP = null;
                targetPath.traverse({
                    JSXElement(childPath) {
                        if (childPath.node === firstChildNode && !childP) childP = childPath;
                    }
                });
                if (childP) targetPath = childP;
            }
        }
    }

    if (targetPath) {
        let safeJsx = newJsx.trim();
        safeJsx = safeJsx.replace(/^```[a-zA-Z]*\n?/, '').replace(/```$/, '').trim();
        const { jsxPart } = extractTrailingJs(safeJsx);
        
        // Clean up common LLM artifacts
        let cleanJsx = jsxPart.trim();
        cleanJsx = cleanJsx.replace(/<\/(?:input|img|br|hr|link|meta)>/gi, '');
        cleanJsx = cleanJsx.replace(/<!--([\s\S]*?)-->/g, '{/*$1*/}');
        cleanJsx = cleanJsx.replace(/<(img|input|br|hr)([^>]*?)(?<!\/)>/g, '<$1$2 />');
        
        let newAst = null;
        let maxRetries = 10;
        let success = false;
        let lastError = null;

        while (maxRetries > 0 && !success) {
            try {
                newAst = parser.parseExpression(cleanJsx, { plugins: ['jsx', 'typescript'] });
                success = true;
            } catch (e) {
                lastError = e;
                if (e.message.includes('Unterminated JSX contents') || e.message.includes('Expected corresponding JSX closing tag')) {
                    cleanJsx = cleanJsx + '\n</div>';
                    maxRetries--;
                } else {
                    break;
                }
            }
        }

        if (success && newAst) {
            targetPath.replaceWith(newAst);
            const outputCode = generate(ast, {}, code).code;
            fs.writeFileSync(filePath, outputCode);
            return true;
        } else {
            console.error("Failed to parse LLM JSX", lastError?.message);
            return false;
        }
    }
    return false;
}

function getStateVariables(filePath) {
    if (!fs.existsSync(filePath)) return [];
    try {
        const code = fs.readFileSync(filePath, 'utf-8');
        const ast = parser.parse(code, {
            sourceType: 'module',
            plugins: ['jsx', 'typescript']
        });
        const vars = [];
        traverse(ast, {
            VariableDeclarator(path) {
                if (
                    path.node.init &&
                    path.node.init.type === 'CallExpression' &&
                    path.node.init.callee &&
                    path.node.init.callee.name === 'useState' &&
                    path.node.id &&
                    path.node.id.type === 'ArrayPattern' &&
                    path.node.id.elements.length > 0 &&
                    path.node.id.elements[0]
                ) {
                    const varName = path.node.id.elements[0].name;
                    let initialValue = 'undefined';
                    if (path.node.init.arguments.length > 0) {
                        const arg = path.node.init.arguments[0];
                        if (arg.start != null && arg.end != null) {
                            initialValue = code.slice(arg.start, arg.end);
                        } else {
                            initialValue = generate(arg).code;
                        }
                    }
                    vars.push({ name: varName, initialValue });
                }
            }
        });
        return vars;
    } catch (e) {
        console.error('Error in getStateVariables:', e);
        return [];
    }
}


