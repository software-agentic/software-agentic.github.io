/**
 * サーバー起動時に 1 度だけ実行される Next.js のフック。
 * 既存データの保管場所を正規表記へ揃える移行処理をここで流す。
 */
export async function register(): Promise<void> {
  // Edge ランタイムでは Prisma を使えないため Node.js のときだけ実行する
  if (process.env.NEXT_RUNTIME !== 'nodejs') return;

  try {
    const { normalizeStoredLocations } = await import('@/lib/location-backfill');
    const updated = await normalizeStoredLocations();
    if (updated > 0) console.info(`[startup] 保管場所の表記を統一しました（${updated} 件）`);
  } catch (error) {
    // 移行に失敗してもアプリ自体は起動させる（次回起動時に再試行される）
    console.error('[startup] 保管場所の表記統一に失敗しました', error);
  }
}
