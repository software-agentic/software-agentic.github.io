import { NextResponse, type NextRequest } from 'next/server';

import { SESSION_COOKIE, readToken } from '@/lib/session-token';

/**
 * セッション Cookie の署名を検証し、未ログインなら /login へ誘導する。
 * 署名が壊れた Cookie は削除してからリダイレクトする（無限ループ防止）。
 *
 * Middleware は Edge ランタイムで DB を参照できないため、ここでは署名の検証だけを行い、
 * 「そのユーザーが今も有効か」の確認は Server Component 側（getCurrentUser）で行う。
 * ログイン済みユーザーの /login → / への転送も、DB を見られるログイン画面側に任せている。
 */
export async function middleware(request: NextRequest): Promise<NextResponse> {
  const rawToken = request.cookies.get(SESSION_COOKIE)?.value;
  const userId = await readToken(rawToken);
  const { pathname } = request.nextUrl;

  if (!userId && pathname !== '/login') {
    const url = request.nextUrl.clone();
    url.pathname = '/login';
    url.search = pathname === '/' ? '' : `?next=${encodeURIComponent(pathname)}`;
    const response = NextResponse.redirect(url);
    if (rawToken) response.cookies.delete(SESSION_COOKIE);
    return response;
  }

  return NextResponse.next();
}

export const config = {
  matcher: ['/((?!api/health|_next/static|_next/image|favicon.ico|manifest.webmanifest|icon.svg).*)'],
};
