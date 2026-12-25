# syntax=docker/dockerfile:1

# ---- 依存関係のインストール ----
FROM node:22-slim AS deps
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends openssl ca-certificates && rm -rf /var/lib/apt/lists/*
COPY package.json package-lock.json ./
RUN npm ci

# ---- ビルド ----
FROM deps AS builder
WORKDIR /app
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
# ビルド時は実 DB に触らないダミー URL で Prisma Client を生成する
ENV DATABASE_URL="file:/tmp/build.db"
RUN npm run build

# ---- 本番実行 ----
FROM node:22-slim AS runner
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends openssl ca-certificates && rm -rf /var/lib/apt/lists/*
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force
COPY --from=builder /app/node_modules/.prisma ./node_modules/.prisma
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/public ./public
COPY --from=builder /app/next.config.ts ./next.config.ts
COPY prisma ./prisma

EXPOSE 3000
# 起動時に未適用のマイグレーションを流してから Next.js を起動する
CMD ["npm", "run", "start"]
