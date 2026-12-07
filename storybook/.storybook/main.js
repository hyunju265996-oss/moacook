

import path from 'node:path';

/** @type { import('@storybook/html-vite').StorybookConfig } */
const config = {
  staticDirs: [{ from: '../../app', to: '/moacook-app' }],
  "stories": [
    "../stories/**/*.mdx",
    "../stories/**/*.stories.@(js|jsx|mjs|ts|tsx)"
  ],
  "addons": [
    "@chromatic-com/storybook",
    "@storybook/addon-vitest",
    "@storybook/addon-a11y",
    "@storybook/addon-docs"
  ],
  "framework": "@storybook/html-vite",
  // 문서 페이지(.mdx)가 저장소의 docs/ 폴더와 design-tokens.json 을 그대로 읽어 온다.
  viteFinal: async (config) => {
    config.server = config.server || {};
    config.server.fs = {
      ...(config.server.fs || {}),
      allow: [...((config.server.fs && config.server.fs.allow) || []), path.resolve(import.meta.dirname, '../..')],
    };
    return config;
  }
};
export default config;