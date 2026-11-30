import { defineConfig } from '@rspress/core';
import fs from 'node:fs';
import path from 'node:path';

const mapping = JSON.parse(fs.readFileSync(path.resolve('dist/web/storage-map.json'), 'utf8'));
const production = /^https:\/\//.test(mapping.bases.web) || Boolean(mapping.worker_names);
const origin = /^https:\/\//.test(mapping.bases.web) ? new URL(mapping.bases.web).origin : undefined;

// Use Rspress 2 Default exactly as shipped. No theme override or custom layout.
export default defineConfig({
  root: 'site/docs',
  outDir: 'site-build',
  base: production ? '/' : '/web/',
  siteOrigin: origin,
  title: 'MPKB',
  description: 'Minecraft 整合包知识库 · 多版本、静态检索与 AI 阅读',
  lang: 'zh',
  llms: true,
  route: { cleanUrls: production },
  themeConfig: {
    nav: [
      { text: '首页', link: '/' },
      { text: '知识查询', link: '/search' },
      { text: '使用指南', link: '/guide/overview', activeMatch: '^/guide/' },
      { text: 'AI 阅读', link: '/guide/ai' },
    ],
    sidebar: {
      '/guide/': [{
        text: '使用指南',
        items: [
          { text: '知识库介绍', link: '/guide/overview' },
          { text: 'AI 阅读与引用', link: '/guide/ai' },
          { text: '数据与部署', link: '/guide/architecture' },
        ],
      }],
    },
    socialLinks: [{ icon: 'github', mode: 'link', content: 'https://github.com/yanxiatao/MPKB' }],
  },
});
