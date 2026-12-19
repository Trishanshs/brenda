import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const REGISTRY_DIR = path.join(__dirname, '..', 'registry');

function processDirectory(dir) {
  const files = fs.readdirSync(dir);
  for (const file of files) {
    const fullPath = path.join(dir, file);
    if (fs.statSync(fullPath).isDirectory()) {
      processDirectory(fullPath);
    } else if (fullPath.endsWith('.tsx')) {
      let content = fs.readFileSync(fullPath, 'utf8');
      
      const replacements = [
        // Grid cols
        { old: /grid-cols-1 md:grid-cols-2/g, new: "grid-cols-2 max-md:grid-cols-1" },
        { old: /grid-cols-1 md:grid-cols-3/g, new: "grid-cols-3 max-md:grid-cols-1" },
        { old: /grid-cols-1 md:grid-cols-4/g, new: "grid-cols-4 max-md:grid-cols-1" },
        { old: /grid-cols-2 md:grid-cols-4/g, new: "grid-cols-4 max-md:grid-cols-2" },
        { old: /grid-cols-1 sm:grid-cols-2 lg:grid-cols-4/g, new: "grid-cols-4 max-lg:grid-cols-2 max-md:grid-cols-1" },
        { old: /grid-cols-1 sm:grid-cols-2 lg:grid-cols-3/g, new: "grid-cols-3 max-lg:grid-cols-2 max-md:grid-cols-1" },
        { old: /grid-cols-1 lg:grid-cols-2/g, new: "grid-cols-2 max-lg:grid-cols-1" },
        { old: /grid-cols-1 lg:grid-cols-3/g, new: "grid-cols-3 max-lg:grid-cols-1" },
        
        // Flex direction
        { old: /flex-col md:flex-row/g, new: "flex-row max-md:flex-col" },
        { old: /flex-col lg:flex-row/g, new: "flex-row max-lg:flex-col" },
        { old: /flex-col md:flex-row-reverse/g, new: "flex-row-reverse max-md:flex-col" },
        { old: /flex-col sm:flex-row/g, new: "flex-row max-md:flex-col" },
        
        // Widths
        { old: /w-full md:w-1\/2/g, new: "w-1/2 max-md:w-full" },
        { old: /w-full lg:w-1\/2/g, new: "w-1/2 max-lg:w-full" },
        { old: /w-full md:w-1\/3/g, new: "w-1/3 max-md:w-full" },
        { old: /w-full md:w-2\/3/g, new: "w-2/3 max-md:w-full" },
        
        // Text align
        { old: /text-center md:text-left/g, new: "text-left max-md:text-center" },
        
        // Margin/Padding
        { old: /py-16 md:py-24/g, new: "py-24 max-md:py-16" },
        { old: /mb-8 md:mb-0/g, new: "mb-0 max-md:mb-8" },
        { old: /mb-4 md:mb-0/g, new: "mb-0 max-md:mb-4" },
        { old: /mt-8 md:mt-0/g, new: "mt-0 max-md:mt-8" },
        { old: /mt-16 sm:mt-24 lg:mt-0/g, new: "mt-0 max-lg:mt-24 max-md:mt-16" },
        
        // Text sizes
        { old: /text-3xl md:text-4xl/g, new: "text-4xl max-md:text-3xl" },
        { old: /text-3xl md:text-5xl/g, new: "text-5xl max-md:text-3xl" },
        { old: /text-4xl sm:text-6xl/g, new: "text-6xl max-md:text-4xl" },
        { old: /text-5xl md:text-7xl/g, new: "text-7xl max-md:text-5xl" },
        { old: /text-lg md:text-xl/g, new: "text-xl max-md:text-lg" },
        
        // Display
        { old: /hidden md:block/g, new: "block max-md:hidden" },
        { old: /hidden md:flex/g, new: "flex max-md:hidden" },
        
        // Other
        { old: /mx-auto md:mx-0/g, new: "mx-0 max-md:mx-auto" },
        { old: /justify-center md:justify-start/g, new: "justify-start max-md:justify-center" },
      ];
      
      let newContent = content;
      for (const rep of replacements) {
        newContent = newContent.replace(rep.old, rep.new);
      }
      
      if (newContent !== content) {
        fs.writeFileSync(fullPath, newContent, 'utf8');
        console.log(`Updated ${file}`);
      }
    }
  }
}

processDirectory(REGISTRY_DIR);
console.log('Migration complete.');
