export function generateTailwindClasses(state, prefix = '') {
    const coreClasses = [];

    // Layout
    if (state.layout.display) coreClasses.push(state.layout.display);
    if (state.layout.position) coreClasses.push(state.layout.position);

    // Flex
    if (state.layout.display === 'flex' || state.layout.display === 'inline-flex' || state.layout.display === 'grid') {
        if (state.flex.direction) coreClasses.push(`flex-${state.flex.direction}`);
        if (state.flex.wrap) coreClasses.push(`flex-${state.flex.wrap}`);
        if (state.flex.justify) coreClasses.push(`justify-${state.flex.justify}`);
        if (state.flex.align) coreClasses.push(`items-${state.flex.align}`);
        if (state.flex.gap) coreClasses.push(`gap-${state.flex.gap}`);
    }

    // Spacing
    Object.entries(state.spacing).forEach(([key, val]) => {
        if (val) {
            if (val.startsWith('-')) {
                coreClasses.push(`-${key}-${val.substring(1)}`);
            } else {
                coreClasses.push(`${key}-${val}`);
            }
        }
    });

    // Appearance
    if (state.appearance.opacity) coreClasses.push(`opacity-${state.appearance.opacity}`);
    if (state.appearance.bgColor) coreClasses.push(`bg-${state.appearance.bgColor}`);
    if (state.appearance.textColor) coreClasses.push(`text-${state.appearance.textColor}`);
    if (state.appearance.rounded) {
        if (state.appearance.rounded === 'DEFAULT') coreClasses.push('rounded');
        else coreClasses.push(`rounded-${state.appearance.rounded}`);
    }
    if (state.appearance.shadow) {
        if (state.appearance.shadow === 'DEFAULT') coreClasses.push('shadow');
        else coreClasses.push(`shadow-${state.appearance.shadow}`);
    }

    // Sizing
    if (state.sizing.w) coreClasses.push(`w-${state.sizing.w}`);
    if (state.sizing.h) coreClasses.push(`h-${state.sizing.h}`);

    // Typography
    if (state.typography.textAlign) coreClasses.push(`text-${state.typography.textAlign}`);
    if (state.typography.fontSize) coreClasses.push(`text-${state.typography.fontSize}`);
    if (state.typography.fontWeight) coreClasses.push(`font-${state.typography.fontWeight}`);

    // Apply prefix to core classes
    const classes = coreClasses.map(cls => `${prefix}${cls}`);

    // Other (unprefixed, because they are already raw and might belong to other breakpoints)
    if (state.otherClasses && state.otherClasses.length > 0) {
        classes.push(...state.otherClasses);
    }

    // Return deduplicated string
    return [...new Set(classes)].join(' ');
}
