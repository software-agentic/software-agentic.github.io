import path from 'node:path';

import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  // リポジトリ上位の lockfile を誤検出しないようトレースの基準を固定する
  outputFileTracingRoot: path.join(__dirname),
  serverExternalPackages: ['@prisma/client'],
};

export default nextConfig;
