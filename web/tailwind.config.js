/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: {
          900: '#14161b',
          800: '#1d2027',
          700: '#2a2f38',
          600: '#3d434e',
        },
      },
      fontFamily: {
        sans: [
          'Pretendard', '-apple-system', 'BlinkMacSystemFont', 'Apple SD Gothic Neo',
          'Malgun Gothic', 'Segoe UI', 'sans-serif',
        ],
      },
      boxShadow: {
        card: '0 1px 2px rgba(16,24,40,.04), 0 10px 24px -18px rgba(16,24,40,.35)',
        pop: '0 12px 32px -12px rgba(16,24,40,.28)',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(6px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        shimmer: {
          '0%': { backgroundPosition: '-420px 0' },
          '100%': { backgroundPosition: '420px 0' },
        },
      },
      animation: {
        'fade-up': 'fade-up .32s cubic-bezier(.22,.61,.36,1) both',
        shimmer: 'shimmer 1.25s linear infinite',
      },
    },
  },
  plugins: [],
}
