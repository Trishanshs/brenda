from pathlib import Path
import re

HOME_JSX = Path(__file__).resolve().parent / "src/pages/Home.jsx"
with open(HOME_JSX, "r") as f:
    content = f.read()

start_idx = content.find('<section className="relative overflow-hidden w-full flex justify-center py-24 bg-white"')
if start_idx == -1:
    print("Section not found")
    exit(1)
end_idx = content.find('</section>', start_idx) + 10

section_code = content[start_idx:end_idx]

# strip any existing data-ast-id inside the section
section_code = re.sub(r'\s*data-ast-id="[^"]+"', '', section_code)

counter = 1
def replace_tag(match):
    global counter
    tag_inner = match.group(1)
    is_self_closing = match.group(2)
    # tag_inner contains everything after < and before /? >
    # for example `div className="x"`
    res = f"<{tag_inner} data-ast-id=\"Home-{counter}-4254\"{is_self_closing}>"
    counter += 1
    return res

# Regex matches <tagname attrs...> or <tagname attrs.../>
# It avoids matching closing tags </tag>
new_section = re.sub(r'<([a-zA-Z][^>]*?)(/?)>', replace_tag, section_code)

new_content = content[:start_idx] + new_section + content[end_idx:]

with open(HOME_JSX, "w") as f:
    f.write(new_content)

print(f"Replaced {counter - 1} tags with data-ast-id")
