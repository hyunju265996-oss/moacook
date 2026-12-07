/** @type { import('@storybook/html-vite').Preview } */
const preview = {
  parameters: {
    options: {storySort: {order: ['문서', '모아쿡', ['A2UI', '카탈로그', '카드', '상태 검수']]}},
    controls: {
      matchers: {
       color: /(background|color)$/i,
       date: /Date$/i,
      },
    },
  },
};

export default preview;