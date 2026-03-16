/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: {
          primary: '#0a0a0b',
          secondary: '#111114',
          tertiary: '#18181c',
        },
        accent: {
          orange: '#ff5c35',
          yellow: '#ffb84d',
          green: '#5de0a0',
        },
        border: 'rgba(255,255,255,0.07)',
      },
      fontFamily: {
        syne: ['Syne', 'sans-serif'],
        inter: ['Inter', 'sans-serif'],
        mono: ['DM Mono', 'monospace'],
      },
    },
  },
  plugins: [],
}
