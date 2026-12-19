export function parseTailwindClasses(classNameString, prefix = '') {
    const classes = (classNameString || '').split(/\s+/).filter(Boolean);
    
    const state = {
        layout: { display: '', position: '' },
        flex: { direction: '', wrap: '', justify: '', align: '', gap: '' },
        spacing: { p: '', px: '', py: '', pt: '', pr: '', pb: '', pl: '', m: '', mx: '', my: '', mt: '', mr: '', mb: '', ml: '' },
        appearance: { opacity: '', bgColor: '', textColor: '', rounded: '', shadow: '' },
        sizing: { w: '', h: '' },
        typography: { textAlign: '', fontSize: '', fontWeight: '' },
        otherClasses: []
    };

    classes.forEach(rawCls => {
        let cls = rawCls;
        
        if (prefix !== '') {
            if (rawCls.startsWith(prefix)) {
                cls = rawCls.substring(prefix.length);
            } else {
                state.otherClasses.push(rawCls);
                return;
            }
        } else {
            // If prefix is '', we must ignore ANY class that has a responsive prefix (contains ':')
            // Except we should allow pseudo-classes like hover: or focus: which we don't currently parse deeply
            // Actually, for simplicity, if it contains ':' we put it in otherClasses
            if (cls.includes(':')) {
                state.otherClasses.push(rawCls);
                return;
            }
        }

        if (cls.includes(':')) {
            state.otherClasses.push(rawCls);
            return;
        }

        // Layout
        if (['flex', 'grid', 'block', 'inline-block', 'hidden'].includes(cls)) { state.layout.display = cls; return; }
        if (['absolute', 'relative', 'fixed', 'sticky'].includes(cls)) { state.layout.position = cls; return; }

        // Flex
        if (cls.startsWith('flex-')) {
            const val = cls.replace('flex-', '');
            if (['row', 'col', 'row-reverse', 'col-reverse'].includes(val)) { state.flex.direction = val; return; }
            if (['wrap', 'nowrap', 'wrap-reverse'].includes(val)) { state.flex.wrap = val; return; }
            if (['1', 'auto', 'initial', 'none'].includes(val)) { state.otherClasses.push(rawCls); return; } 
        }
        if (cls.startsWith('justify-')) { state.flex.justify = cls.replace('justify-', ''); return; }
        if (cls.startsWith('items-')) { state.flex.align = cls.replace('items-', ''); return; }
        if (cls.startsWith('gap-')) { state.flex.gap = cls.replace('gap-', ''); return; }

        // Spacing (p-*, m-*)
        const spacingMatch = cls.match(/^(-?)(p|m)(x|y|t|r|b|l)?-(.+)$/);
        if (spacingMatch) {
            const [_, neg, type, dir, val] = spacingMatch;
            const fullVal = neg ? `-${val}` : val;
            if (!dir) state.spacing[type] = fullVal;
            else state.spacing[`${type}${dir}`] = fullVal;
            return;
        }

        // Appearance
        if (cls.startsWith('opacity-')) { state.appearance.opacity = cls.replace('opacity-', ''); return; }
        if (cls.startsWith('bg-')) { state.appearance.bgColor = cls.replace('bg-', ''); return; }
        if (cls.startsWith('text-')) {
            const val = cls.replace('text-', '');
            if (['left', 'center', 'right', 'justify'].includes(val)) { state.typography.textAlign = val; return; }
            if (['xs', 'sm', 'base', 'lg', 'xl', '2xl', '3xl', '4xl', '5xl', '6xl', '7xl', '8xl', '9xl'].includes(val)) { state.typography.fontSize = val; return; }
            state.appearance.textColor = val; return;
        }
        if (cls.startsWith('rounded')) {
            const val = cls.replace('rounded', '') || 'DEFAULT';
            state.appearance.rounded = val.startsWith('-') ? val.substring(1) : val; return;
        }
        if (cls.startsWith('shadow')) {
            const val = cls.replace('shadow', '') || 'DEFAULT';
            state.appearance.shadow = val.startsWith('-') ? val.substring(1) : val; return;
        }

        // Sizing
        if (cls.startsWith('w-')) { state.sizing.w = cls.replace('w-', ''); return; }
        if (cls.startsWith('h-')) { state.sizing.h = cls.replace('h-', ''); return; }

        // Typography
        if (cls.startsWith('font-')) { state.typography.fontWeight = cls.replace('font-', ''); return; }

        state.otherClasses.push(rawCls);
    });

    return state;
}

export function computeInheritedState(classNameString, activePrefix) {
    let inherited = parseTailwindClasses('', ''); // get empty state structure
    
    if (activePrefix === '') return inherited;
    
    // Parse Base (Desktop)
    const baseState = parseTailwindClasses(classNameString, '');
    mergeStates(inherited, baseState);
    
    if (activePrefix === 'max-md:') {
        // If editing mobile, inherit from tablet as well
        const tabletState = parseTailwindClasses(classNameString, 'max-lg:');
        mergeStates(inherited, tabletState);
    }
    
    return inherited;
}

function mergeStates(target, source) {
    for (const category in source) {
        if (category === 'otherClasses') continue;
        for (const prop in source[category]) {
            if (source[category][prop] !== '') {
                target[category][prop] = source[category][prop];
            }
        }
    }
}
