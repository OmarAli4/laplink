// Builds shop/static/shop/css/tailwind.css. Rebuild after adding or changing classes in a template:
//   npx tailwindcss@3.4.19 -o shop/static/shop/css/tailwind.css --minify
// Without Node, use the standalone tailwindcss v3.4 program from
// https://github.com/tailwindlabs/tailwindcss/releases with the same options.
module.exports = {
    content: ['./{shop,cart,orders,coupons,actions}/**/*.{html,py}'],
    theme: {
        extend: {
            colors: {
                ink: { DEFAULT: '#1D1D1F', strong: '#111827', muted: '#6E6E73' },
                surface: { DEFAULT: '#FFFFFF', soft: '#F5F5F7', hover: '#E8E8ED' },
                apple: { link: '#0066CC', 'link-hover': '#004C99' },
            },
            fontFamily: {
                sans: ['"Plus Jakarta Sans"', '"Cairo"', '"Readex Pro"', 'sans-serif'],
                display: ['"Outfit"', '"Cairo"', '"Readex Pro"', 'sans-serif'],
                arabic: ['"Cairo"', '"Readex Pro"', 'sans-serif'],
                mono: ['"JetBrains Mono"', 'monospace'],
                'tech-mono': ['"JetBrains Mono"', 'monospace'],
                cyber: ['"Outfit"', '"Cairo"', 'sans-serif'],
            },
        },
    },
};
