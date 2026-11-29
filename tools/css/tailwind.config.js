// Tailwind config for the committed stylesheet (lives in tools/css so Railway's Nixpacks does not mistake the repo for a Node app).
// Rebuild the committed stylesheet after changing classes in templates/JS:  cd tools/css && npm install && npm run build:css
module.exports = {
  content: [
    '../../backend/templates/**/*.html',
    '../../backend/web/**/*.html',
    '../../backend/web/js/**/*.js',
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Plus Jakarta Sans', 'Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        display: ['Plus Jakarta Sans', 'Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        accent: ['Playfair Display', 'Georgia', 'serif'],
      },
      colors: {
        brandBg: '#F8FAFC',
        brandDark: '#0F172A',
        brandInk: '#1E293B',
        brandGray: '#64748B',
        mint: '#CCFBF1',
        brandTeal: '#0F766E',
      },
      boxShadow: {
        soft: '0 2px 4px rgba(15,23,42,0.04), 0 4px 12px rgba(15,23,42,0.03)',
        premium: '0 2px 4px rgba(15,23,42,0.03), 0 12px 24px -8px rgba(15,23,42,0.08), 0 0 0 1px rgba(15,23,42,0.02)',
        lifted: '0 4px 8px rgba(15,23,42,0.04), 0 16px 32px -12px rgba(15,23,42,0.12), 0 0 0 1px rgba(15,23,42,0.03)',
        floating: '0 20px 40px -8px rgba(15,23,42,0.15), 0 8px 16px -6px rgba(15,23,42,0.08)',
      },
      borderRadius: { card: '20px' },
    },
  },
};
