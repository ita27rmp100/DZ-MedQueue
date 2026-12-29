/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#0B1B2B',
          900: '#102438',
          800: '#17324B',
          700: '#224661',
          600: '#315B78',
        },
        teal: {
          50: '#EAF6F5',
          100: '#D2EAE8',
          200: '#A7D5D1',
          600: '#0E7C78',
          700: '#0B6461',
          800: '#095251',
        },
        canvas: '#F4F6F7',
        line: '#E1E7EB',
        ink: {
          DEFAULT: '#182B3A',
          muted: '#5D7080',
          subtle: '#8495A3',
        },
        clinical: {
          green: '#1B7A4B',
          greenBg: '#E9F6EE',
          amber: '#A8640B',
          amberBg: '#FDF3E3',
          red: '#B33232',
          redBg: '#FDECEC',
          slate: '#4C6070',
          slateBg: '#EEF2F5',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Segoe UI', 'Roboto', 'Noto Sans Arabic', 'Tahoma', 'sans-serif'],
        mono: ['JetBrains Mono', 'SFMono-Regular', 'Consolas', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(16, 36, 56, 0.04)',
        raised: '0 4px 16px rgba(16, 36, 56, 0.08)',
      },
      borderRadius: {
        card: '8px',
      },
    },
  },
  plugins: [],
};
