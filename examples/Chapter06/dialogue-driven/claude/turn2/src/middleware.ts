import { NextResponse, type NextRequest } from 'next/server';

import { SESSION_COOKIE, readToken } from '@/lib/session-token';

/**
 * セッション Cookie を検証し、未ログインなら /login へ誘導する。
 * 署名が壊れた Cookie は削除してからリダイレクトする（無限ループ防止）。
 */
export async function middleware(request: NextRequest): Promise<NextResponse> {
  const rawToken = request.cookies.get(SESSION_COOKIE)?.value;
  const user = await readToken(rawToken);
  const { pathname } = request.nextUrl;

  if (!user && pathname !== '/login') {
    const url = request.nextUrl.clone();
    url.pathname = '/login';
    url.search = pathname === '/' ? '' : `?next=${encodeURIComponent(pathname)}`;
    const response = NextResponse.redirect(url);
    if (rawToken) response.cookies.delete(SESSION_COOKIE);
    return response;
  }

  if (user && pathname === '/login') {
    const url = request.nextUrl.clone();
    url.pathname = '/';
    url.search = '';
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ['/((?!api/health|_next/static|_next/image|favicon.ico|manifest.webmanifest|icon.svg).*)'],
};
