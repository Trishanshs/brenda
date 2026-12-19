const fs = require('fs');
let code = fs.readFileSync('src/pages/Home.jsx', 'utf-8');

// Find the <p> tag with **ACTIVE AURA PROFILE:**
const pStart = code.indexOf('<p className="text-lg text-slate-600 leading-relaxed mb-8 max-w-3xl mx-auto" data-ast-id="Home-5-7957">**ACTIVE AURA PROFILE:**');
if (pStart !== -1) {
    const pEnd = code.indexOf('</p>', pStart);
    if (pEnd !== -1) {
        let pContent = code.substring(pStart, pEnd + 4);
        
        // Extract the text inside the p tag
        const textMatch = pContent.match(/>([\s\S]*?)<\/p>/);
        if (textMatch) {
            let text = textMatch[1].trim();
            
            const paragraphs = text.split(/\n\n+/);
            let jsxStr = '';
            paragraphs.forEach((p, index) => {
                let formattedP = p.replace(/\*\*(.*?)\*\*/g, '<strong className="font-bold text-slate-900">$1</strong>');
                formattedP = formattedP.replace(/\n/g, '<br />');
                jsxStr += `    <p className="text-lg text-slate-600 leading-relaxed ${index === paragraphs.length - 1 ? 'mb-8' : 'mb-4'} max-w-3xl mx-auto text-left" data-ast-id="Home-5-7957-${index}">${formattedP}</p>\n`;
            });
            
            code = code.substring(0, pStart) + jsxStr + code.substring(pEnd + 4);
            fs.writeFileSync('src/pages/Home.jsx', code);
            console.log("Successfully formatted Home.jsx!");
        }
    }
}
