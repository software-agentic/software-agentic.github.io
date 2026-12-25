import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import {
  AlertTriangle, ArrowDownToLine, ArrowUpFromLine, Boxes, CheckCircle2, ClipboardList,
  FileSpreadsheet, Gauge, LogOut, MapPin, Menu, PackagePlus, Pencil, Plus, Search,
  ShieldCheck, Upload, UserPlus, UsersRound, X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { api, apiForm, dateTime, number, yen } from "./api";
import type { Member, Movement, Part, Summary, User } from "./types";

type Page = "dashboard" | "parts" | "movements" | "members";
type DialogMode = { kind: "part"; part?: Part } | { kind: "movement"; type: "IN" | "OUT"; part?: Part } | { kind: "import" } | { kind: "member" } | null;
type ImportRow = { rowNumber: number; modelNumber: string; name: string; category: string; location: string; unitPrice: number; reorderPoint: number; note: string; status: "new" | "existing" | "error"; errors: string[] };

const nav: Array<{ id: Page; label: string; Icon: LucideIcon; adminOnly?: boolean }> = [
  { id: "dashboard" as const, label: "概要", Icon: Gauge },
  { id: "parts" as const, label: "部品", Icon: Boxes },
  { id: "movements" as const, label: "履歴", Icon: ClipboardList },
  { id: "members" as const, label: "メンバー", Icon: UsersRound, adminOnly: true },
];

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);
  useEffect(() => { api<{ user: User }>("/api/auth/me").then(r => setUser(r.user)).catch(() => {}).finally(() => setChecking(false)); }, []);
  if (checking) return <LoadingScreen />;
  if (!user) return <Login onLogin={setUser} />;
  return <InventoryApp user={user} onLogout={() => setUser(null)} />;
}

function InventoryApp({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [page, setPage] = useState<Page>("dashboard");
  const [dialog, setDialog] = useState<DialogMode>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);
  const visibleNav = nav.filter(item => !item.adminOnly || user.role === "admin");
  const go = (next: Page) => { setPage(next); setMenuOpen(false); document.title = `${nav.find(n => n.id === next)?.label} | Parts Ledger`; };
  const completed = () => { setDialog(null); setRefreshKey(k => k + 1); };
  const logout = async () => { await api("/api/auth/logout", { method: "POST" }); onLogout(); };

  return <div className="app-shell">
    <a className="skip-link" href="#main">本文へ移動</a>
    <aside className={`sidebar ${menuOpen ? "is-open" : ""}`}>
      <div className="brand"><span className="brand-mark"><Boxes aria-hidden="true" /></span><span>Parts Ledger<small>部品在庫台帳</small></span></div>
      <nav aria-label="メイン">
        {visibleNav.map(({ id, label, Icon }) => <button className={page === id ? "active" : ""} key={id} onClick={() => go(id)}><Icon aria-hidden="true" />{label}</button>)}
      </nav>
      <div className="sidebar-foot"><span className="user-avatar" aria-hidden="true">{user.displayName.slice(0, 1)}</span><span><strong>{user.displayName}</strong><small>{user.username} · {user.role === "admin" ? "管理者" : "メンバー"}</small></span><button className="icon-button" onClick={logout} aria-label="ログアウト"><LogOut /></button></div>
    </aside>
    {menuOpen && <button className="scrim" aria-label="メニューを閉じる" onClick={() => setMenuOpen(false)} />}
    <div className="content-shell">
      <header className="mobile-header"><button className="icon-button" aria-label="メニューを開く" onClick={() => setMenuOpen(true)}><Menu /></button><span className="brand-compact">Parts Ledger</span><span className="user-avatar" aria-hidden="true">{user.displayName.slice(0, 1)}</span></header>
      <main id="main" tabIndex={-1}>
        {page === "dashboard" && <Dashboard refreshKey={refreshKey} onDialog={setDialog} onNavigate={go} />}
        {page === "parts" && <Parts refreshKey={refreshKey} onDialog={setDialog} />}
        {page === "movements" && <Movements refreshKey={refreshKey} />}
        {page === "members" && user.role === "admin" && <Members refreshKey={refreshKey} onDialog={setDialog} />}
      </main>
      <nav className="bottom-nav" aria-label="モバイル">
        {visibleNav.map(({ id, label, Icon }) => <button className={page === id ? "active" : ""} key={id} onClick={() => go(id)}><Icon aria-hidden="true" /><span>{label}</span></button>)}
      </nav>
    </div>
    {dialog?.kind === "part" && <PartDialog part={dialog.part} onClose={() => setDialog(null)} onSaved={completed} />}
    {dialog?.kind === "movement" && <MovementDialog initialType={dialog.type} initialPart={dialog.part} onClose={() => setDialog(null)} onSaved={completed} />}
    {dialog?.kind === "import" && <ImportDialog onClose={() => setDialog(null)} onImported={completed} />}
    {dialog?.kind === "member" && <MemberDialog onClose={() => setDialog(null)} onSaved={completed} />}
  </div>;
}

function PageHeader({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: ReactNode }) {
  return <div className="page-header"><div><p className="eyebrow">{eyebrow}</p><h1 tabIndex={-1}>{title}</h1><p>{description}</p></div>{action}</div>;
}

function Dashboard({ refreshKey, onDialog, onNavigate }: { refreshKey: number; onDialog: (d: DialogMode) => void; onNavigate: (p: Page) => void }) {
  const [data, setData] = useState<{ summary: Summary; recent: Movement[] }>();
  const [error, setError] = useState("");
  useEffect(() => { setError(""); api<{ summary: Summary; recent: Movement[] }>("/api/dashboard").then(setData).catch(e => setError(e.message)); }, [refreshKey]);
  return <>
    <PageHeader eyebrow="STOCK CONTROL" title="在庫のいま" description="部品の状態と直近の動きを、ひと目で確認できます。" action={<button className="button primary" onClick={() => onDialog({ kind: "movement", type: "IN" })}><PackagePlus />入出庫を記録</button>} />
    {error ? <ErrorState message={error} /> : !data ? <DashboardSkeleton /> : <>
      {Number(data.summary.low_stock_count) > 0 && <button className="stock-alert" onClick={() => onNavigate("parts")}><AlertTriangle aria-hidden="true" /><span><strong>発注点以下の部品が {number.format(Number(data.summary.low_stock_count))} 件あります</strong><small>部品一覧で対象を確認してください</small></span><span aria-hidden="true">→</span></button>}
      <section className="metric-grid" aria-label="在庫サマリー">
        <Metric label="登録部品" value={`${number.format(Number(data.summary.part_count))} 種`} note="使用中の部品" />
        <Metric label="在庫総数" value={`${number.format(Number(data.summary.total_stock))} 点`} note="全部品の合計" />
        <Metric label="在庫金額" value={yen.format(Number(data.summary.inventory_value))} note="現在単価で算出" featured />
      </section>
      <section className="section-block"><div className="section-title"><div><p className="eyebrow">RECENT LOG</p><h2>最近の入出庫</h2></div><button className="button ghost" onClick={() => onNavigate("movements")}>すべて見る</button></div>
        {data.recent.length ? <MovementList movements={data.recent} compact /> : <Empty icon={<ClipboardList />} title="履歴はまだありません" body="最初の入庫を記録すると、ここに表示されます。" action={<button className="button primary" onClick={() => onDialog({ kind: "movement", type: "IN" })}>入庫を記録</button>} />}
      </section>
    </>}
  </>;
}

function Metric({ label, value, note, featured }: { label: string; value: string; note: string; featured?: boolean }) {
  return <article className={`metric ${featured ? "featured" : ""}`}><p>{label}</p><strong>{value}</strong><small>{note}</small></article>;
}

function Parts({ refreshKey, onDialog }: { refreshKey: number; onDialog: (d: DialogMode) => void }) {
  const [parts, setParts] = useState<Part[]>([]), [q, setQ] = useState(""), [lowOnly, setLowOnly] = useState(false);
  const [loading, setLoading] = useState(true), [error, setError] = useState("");
  useEffect(() => { const timer = setTimeout(() => { setLoading(true); setError(""); api<{ parts: Part[] }>(`/api/parts?q=${encodeURIComponent(q)}&low=${lowOnly}`).then(r => setParts(r.parts)).catch(e => setError(e.message)).finally(() => setLoading(false)); }, 180); return () => clearTimeout(timer); }, [q, lowOnly, refreshKey]);
  return <>
    <PageHeader eyebrow="PARTS MASTER" title="部品一覧" description="型番、単価、保管場所と現在庫を管理します。" action={<div className="header-actions"><button className="button ghost" onClick={() => onDialog({ kind: "import" })}><FileSpreadsheet />Excel一括登録</button><button className="button primary" onClick={() => onDialog({ kind: "part" })}><Plus />部品を登録</button></div>} />
    <div className="toolbar"><label className="search"><Search aria-hidden="true" /><span className="sr-only">部品を検索</span><input type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="型番・名称・保管場所で検索" /></label><label className="check"><input type="checkbox" checked={lowOnly} onChange={e => setLowOnly(e.target.checked)} />発注点以下のみ</label></div>
    {error ? <ErrorState message={error} /> : loading ? <TableSkeleton /> : parts.length ? <div className="parts-list">{parts.map(part => <PartCard key={part.id} part={part} onDialog={onDialog} />)}</div> : <Empty icon={<Boxes />} title={q || lowOnly ? "条件に合う部品がありません" : "部品はまだありません"} body={q || lowOnly ? "検索条件を変えてお試しください。" : "最初の部品を登録して在庫管理を始めましょう。"} action={!q && !lowOnly && <button className="button primary" onClick={() => onDialog({ kind: "part" })}>部品を登録</button>} />}
  </>;
}

function PartCard({ part, onDialog }: { part: Part; onDialog: (d: DialogMode) => void }) {
  const low = Number(part.stock) <= Number(part.reorder_point);
  return <article className="part-card">
    <div className="part-main"><div className="model-line"><code>{part.model_number}</code>{low && <span className="status danger"><AlertTriangle />発注点以下</span>}</div><h2>{part.name}</h2><div className="part-meta">{part.category && <span>{part.category}</span>}{part.location && <span><MapPin />{part.location}</span>}</div></div>
    <div className="stock-cell"><span>現在庫</span><strong>{number.format(Number(part.stock))}<small> 点</small></strong><small>発注点 {number.format(Number(part.reorder_point))}</small></div>
    <div className="price-cell"><span>単価</span><strong>{yen.format(Number(part.unit_price))}</strong></div>
    <div className="part-actions"><button className="button in" onClick={() => onDialog({ kind: "movement", type: "IN", part })}><ArrowDownToLine />入庫</button><button className="button out" onClick={() => onDialog({ kind: "movement", type: "OUT", part })}><ArrowUpFromLine />出庫</button><button className="icon-button" onClick={() => onDialog({ kind: "part", part })} aria-label={`${part.model_number}を編集`}><Pencil /></button></div>
  </article>;
}

function Movements({ refreshKey }: { refreshKey: number }) {
  const [items, setItems] = useState<Movement[]>([]), [q, setQ] = useState(""), [type, setType] = useState("");
  const [loading, setLoading] = useState(true), [error, setError] = useState("");
  useEffect(() => { const timer = setTimeout(() => { setLoading(true); api<{ movements: Movement[] }>(`/api/movements?q=${encodeURIComponent(q)}&type=${type}`).then(r => { setItems(r.movements); setError(""); }).catch(e => setError(e.message)).finally(() => setLoading(false)); }, 180); return () => clearTimeout(timer); }, [q, type, refreshKey]);
  return <><PageHeader eyebrow="MOVEMENT LOG" title="入出庫履歴" description="いつ、誰が、何を動かしたかを追跡できます。" />
    <div className="toolbar"><label className="search"><Search aria-hidden="true" /><span className="sr-only">履歴を検索</span><input type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="型番・名称・メモで検索" /></label><label className="select-label"><span className="sr-only">種別</span><select value={type} onChange={e => setType(e.target.value)}><option value="">すべての種別</option><option value="IN">入庫のみ</option><option value="OUT">出庫のみ</option></select></label></div>
    {error ? <ErrorState message={error} /> : loading ? <TableSkeleton /> : items.length ? <MovementList movements={items} /> : <Empty icon={<ClipboardList />} title="履歴が見つかりません" body="検索条件を変えてお試しください。" />}
  </>;
}

function MovementList({ movements, compact }: { movements: Movement[]; compact?: boolean }) {
  return <div className={`movement-list ${compact ? "compact" : ""}`}>{movements.map(m => <article className="movement-row" key={m.id}><span className={`movement-icon ${m.type.toLowerCase()}`}>{m.type === "IN" ? <ArrowDownToLine /> : <ArrowUpFromLine />}</span><div className="movement-part"><code>{m.model_number}</code><strong>{m.name}</strong><small>{m.note || "メモなし"}</small></div><div className="movement-qty"><span className={m.type.toLowerCase()}>{m.type === "IN" ? "+" : "−"}{number.format(Number(m.quantity))} 点</span><small>処理後 {number.format(Number(m.stock_after))} 点</small></div><div className="movement-who"><span>{m.display_name}</span><time dateTime={m.occurred_at}>{dateTime.format(new Date(m.occurred_at))}</time></div></article>)}</div>;
}

function Members({ refreshKey, onDialog }: { refreshKey: number; onDialog: (d: DialogMode) => void }) {
  const [members, setMembers] = useState<Member[]>([]), [loading, setLoading] = useState(true), [error, setError] = useState("");
  useEffect(() => { setLoading(true); api<{ users: Member[] }>("/api/users").then(response => { setMembers(response.users); setError(""); }).catch(e => setError(e.message)).finally(() => setLoading(false)); }, [refreshKey]);
  return <><PageHeader eyebrow="ACCESS CONTROL" title="メンバー管理" description="個別のユーザーIDを発行し、入出庫の担当者を正確に記録します。" action={<button className="button primary" onClick={() => onDialog({ kind: "member" })}><UserPlus />メンバーを追加</button>} />
    <div className="member-note"><ShieldCheck aria-hidden="true" /><div><strong>メンバーごとに専用アカウントを使ってください</strong><p>共有アカウントを使わないことで、入出庫履歴に実際の操作者名が残ります。</p></div></div>
    {error ? <ErrorState message={error} /> : loading ? <TableSkeleton /> : <div className="member-list">{members.map(member => <article className={`member-card ${member.is_active ? "" : "inactive"}`} key={member.id}><span className="member-avatar" aria-hidden="true">{member.display_name.slice(0, 1)}</span><div><h2>{member.display_name}</h2><code>{member.username}</code></div><div className="member-labels"><span className={member.role === "admin" ? "role-admin" : "role-member"}>{member.role === "admin" ? "管理者" : "メンバー"}</span><span>{member.is_active ? "利用中" : "停止中"}</span></div><time dateTime={member.created_at}>追加日 {dateTime.format(new Date(`${member.created_at}Z`))}</time></article>)}</div>}
  </>;
}

function Login({ onLogin }: { onLogin: (u: User) => void }) {
  const [error, setError] = useState(""), [submitting, setSubmitting] = useState(false);
  const submit = async (event: FormEvent<HTMLFormElement>) => { event.preventDefault(); setError(""); setSubmitting(true); const fd = new FormData(event.currentTarget); try { const r = await api<{ user: User }>("/api/auth/login", { method: "POST", body: JSON.stringify({ username: fd.get("username"), password: fd.get("password") }) }); onLogin(r.user); } catch (e) { setError(e instanceof Error ? e.message : "ログインできませんでした。"); } finally { setSubmitting(false); } };
  return <main className="login-page"><section className="login-intro"><div className="brand inverse"><span className="brand-mark"><Boxes /></span><span>Parts Ledger<small>部品在庫台帳</small></span></div><div><p className="eyebrow">YOUR STOCK, ACCOUNTED FOR.</p><h1>部品の流れを、<br />確かな記録に。</h1><p>入庫から出庫まで。部署の在庫をひとつの台帳で管理します。</p></div><p className="login-foot">Inventory control for your team</p></section><section className="login-panel"><form onSubmit={submit} aria-labelledby="login-title"><p className="eyebrow">WELCOME BACK</p><h2 id="login-title">ログイン</h2><p>登録済みのアカウントで続けてください。</p>{error && <div className="form-error" role="alert"><AlertTriangle />{error}</div>}<label>ユーザーID<input name="username" autoComplete="username" required /></label><label>パスワード<input name="password" type="password" autoComplete="current-password" required /></label><button className="button primary wide" disabled={submitting}>{submitting ? "確認中…" : "ログイン"}</button><small className="login-help">アカウントについては管理担当者へお問い合わせください。</small></form></section></main>;
}

function PartDialog({ part, onClose, onSaved }: { part?: Part; onClose: () => void; onSaved: () => void }) {
  const [error, setError] = useState(""), [submitting, setSubmitting] = useState(false); const dialogRef = useDialog(onClose);
  const submit = async (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); setSubmitting(true); setError(""); const f = new FormData(e.currentTarget); const body = Object.fromEntries(f); try { await api(part ? `/api/parts/${part.id}` : "/api/parts", { method: part ? "PUT" : "POST", body: JSON.stringify(body) }); onSaved(); } catch (err) { setError(err instanceof Error ? err.message : "保存できませんでした。"); } finally { setSubmitting(false); } };
  return <dialog ref={dialogRef} className="dialog" aria-labelledby="part-dialog-title"><form onSubmit={submit}><div className="dialog-head"><div><p className="eyebrow">PARTS MASTER</p><h2 id="part-dialog-title">{part ? "部品を編集" : "部品を登録"}</h2></div><button type="button" className="icon-button" onClick={onClose} aria-label="閉じる"><X /></button></div>{error && <div className="form-error" role="alert"><AlertTriangle />{error}</div>}<div className="form-grid"><label>型番 <span aria-hidden="true">*</span><input name="modelNumber" defaultValue={part?.model_number} required maxLength={100} /></label><label>部品名 <span aria-hidden="true">*</span><input name="name" defaultValue={part?.name} required maxLength={200} /></label><label>カテゴリ<input name="category" defaultValue={part?.category} maxLength={100} /></label><label>保管場所<input name="location" defaultValue={part?.location} maxLength={100} /></label><label>単価（円） <span aria-hidden="true">*</span><input name="unitPrice" type="number" inputMode="numeric" min="0" step="1" defaultValue={part?.unit_price ?? 0} required /></label><label>発注点 <span aria-hidden="true">*</span><input name="reorderPoint" type="number" inputMode="numeric" min="0" step="1" defaultValue={part?.reorder_point ?? 0} required /></label><label className="full">備考<textarea name="note" rows={3} defaultValue={part?.note} maxLength={1000} /></label></div><div className="dialog-actions"><button type="button" className="button ghost" onClick={onClose}>キャンセル</button><button className="button primary" disabled={submitting}>{submitting ? "保存中…" : "保存する"}</button></div></form></dialog>;
}

function MemberDialog({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [error, setError] = useState(""), [submitting, setSubmitting] = useState(false); const dialogRef = useDialog(onClose);
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setError("");
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password") || ""), confirmation = String(form.get("confirmation") || "");
    if (password !== confirmation) { setError("確認用パスワードが一致しません。"); return; }
    setSubmitting(true);
    try {
      await api("/api/users", { method: "POST", body: JSON.stringify({ username: form.get("username"), displayName: form.get("displayName"), password }) });
      onSaved();
    } catch (e) { setError(e instanceof Error ? e.message : "メンバーを追加できませんでした。"); } finally { setSubmitting(false); }
  };
  return <dialog ref={dialogRef} className="dialog" aria-labelledby="member-dialog-title"><form onSubmit={submit}><div className="dialog-head"><div><p className="eyebrow">NEW MEMBER</p><h2 id="member-dialog-title">メンバーを追加</h2></div><button type="button" className="icon-button" onClick={onClose} aria-label="閉じる"><X /></button></div><p className="dialog-description">本人専用のユーザーIDと初期パスワードを設定してください。追加後、本人へ安全な方法で伝えます。</p>{error && <div className="form-error" role="alert"><AlertTriangle />{error}</div>}<div className="form-grid"><label>表示名 <span aria-hidden="true">*</span><input name="displayName" autoComplete="name" required maxLength={100} placeholder="例: 山田 太郎" /></label><label>ユーザーID <span aria-hidden="true">*</span><input name="username" autoComplete="off" required minLength={3} maxLength={50} pattern="[A-Za-z0-9._-]+" aria-describedby="username-help" placeholder="例: yamada" /><small id="username-help">半角英数字と . _ -、3〜50文字</small></label><label>初期パスワード <span aria-hidden="true">*</span><input name="password" type="password" autoComplete="new-password" required minLength={10} maxLength={128} aria-describedby="password-help" /><small id="password-help">10文字以上で設定してください</small></label><label>パスワード（確認） <span aria-hidden="true">*</span><input name="confirmation" type="password" autoComplete="new-password" required minLength={10} maxLength={128} /></label></div><div className="dialog-actions"><button type="button" className="button ghost" onClick={onClose}>キャンセル</button><button className="button primary" disabled={submitting}>{submitting ? "追加中…" : "メンバーを追加"}</button></div></form></dialog>;
}

function ImportDialog({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const [preview, setPreview] = useState<{ rows: ImportRow[]; counts: { new: number; existing: number; error: number } }>();
  const [fileName, setFileName] = useState("");
  const [duplicateMode, setDuplicateMode] = useState<"skip" | "update">("skip");
  const [result, setResult] = useState<{ created: number; updated: number; skipped: number }>();
  const [error, setError] = useState(""), [submitting, setSubmitting] = useState(false);
  const dialogRef = useDialog(onClose);
  const previewFile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setError(""); setSubmitting(true);
    const form = new FormData(event.currentTarget); const file = form.get("file");
    if (file instanceof File) setFileName(file.name);
    try { setPreview(await apiForm("/api/parts/import/preview", form)); } catch (e) { setError(e instanceof Error ? e.message : "Excelを読み込めませんでした。"); } finally { setSubmitting(false); }
  };
  const commit = async () => {
    if (!preview) return; setSubmitting(true); setError("");
    try {
      const response = await api<{ created: number; updated: number; skipped: number }>("/api/parts/import/commit", {
        method: "POST", body: JSON.stringify({ rows: preview.rows.filter(row => row.status !== "error"), duplicateMode }),
      });
      setResult(response);
    } catch (e) { setError(e instanceof Error ? e.message : "一括登録できませんでした。"); } finally { setSubmitting(false); }
  };
  const validCount = preview ? preview.counts.new + preview.counts.existing : 0;
  return <dialog ref={dialogRef} className="dialog import-dialog" aria-labelledby="import-dialog-title"><div className="dialog-form">
    <div className="dialog-head"><div><p className="eyebrow">BULK IMPORT</p><h2 id="import-dialog-title">Excel一括登録</h2></div><button type="button" className="icon-button" onClick={onClose} aria-label="閉じる"><X /></button></div>
    {error && <div className="form-error" role="alert"><AlertTriangle />{error}</div>}
    {result ? <div className="import-complete" role="status"><span><CheckCircle2 /></span><h3>一括登録が完了しました</h3><p>新規 <strong>{result.created}件</strong>・更新 <strong>{result.updated}件</strong>・スキップ <strong>{result.skipped}件</strong></p><button className="button primary" onClick={onImported}>部品一覧を確認</button></div> : !preview ? <form onSubmit={previewFile}>
      <div className="import-guide"><h3>Excelの1行目に列名を入れてください</h3><p><strong>必須:</strong> 型番、部品名　<span><strong>任意:</strong> カテゴリ、保管場所、単価、発注点、備考</span></p><p>先頭のシートから最大500件を読み込みます。現在庫は一括登録後に入庫として記録してください。</p></div>
      <label className="file-drop"><Upload aria-hidden="true" /><strong>Excelファイルを選択</strong><span>.xlsx・5MB以下</span><input name="file" type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" required /></label>
      <div className="dialog-actions"><button type="button" className="button ghost" onClick={onClose}>キャンセル</button><button className="button primary" disabled={submitting}>{submitting ? "読み込み中…" : "内容を確認"}</button></div>
    </form> : <>
      <div className="import-summary"><div><span>ファイル</span><strong>{fileName}</strong></div><div className="import-counts"><span className="status-new">新規 {preview.counts.new}件</span><span className="status-existing">既存 {preview.counts.existing}件</span>{preview.counts.error > 0 && <span className="status-error">エラー {preview.counts.error}件</span>}</div></div>
      <div className="import-preview" aria-label="取込内容のプレビュー">{preview.rows.slice(0, 20).map(row => <div className={`import-row ${row.status}`} key={row.rowNumber}><span className="row-number">{row.rowNumber}行</span><div><code>{row.modelNumber || "型番なし"}</code><strong>{row.name || "部品名なし"}</strong>{row.errors.length > 0 && <small>{row.errors.join("／")}</small>}</div><span>{row.status === "new" ? "新規" : row.status === "existing" ? "既存" : "要修正"}</span></div>)}{preview.rows.length > 20 && <p className="preview-more">ほか {preview.rows.length - 20}件</p>}</div>
      {preview.counts.existing > 0 && <fieldset className="duplicate-choice"><legend>既存型番の扱い</legend><label><input type="radio" name="duplicateMode" checked={duplicateMode === "skip"} onChange={() => setDuplicateMode("skip")} /><span><strong>スキップ</strong><small>登録済みの情報を変更しない</small></span></label><label><input type="radio" name="duplicateMode" checked={duplicateMode === "update"} onChange={() => setDuplicateMode("update")} /><span><strong>マスタ情報を更新</strong><small>現在庫は変更しません</small></span></label></fieldset>}
      {preview.counts.error > 0 && <p className="import-warning"><AlertTriangle />エラー行は登録されません。Excelを修正して選び直すこともできます。</p>}
      <div className="dialog-actions"><button type="button" className="button ghost" onClick={() => { setPreview(undefined); setError(""); }}>ファイルを選び直す</button><button className="button primary" onClick={commit} disabled={submitting || validCount === 0}>{submitting ? "登録中…" : `${validCount}件を一括登録`}</button></div>
    </>}
  </div></dialog>;
}

function MovementDialog({ initialType, initialPart, onClose, onSaved }: { initialType: "IN" | "OUT"; initialPart?: Part; onClose: () => void; onSaved: () => void }) {
  const [parts, setParts] = useState<Part[]>([]), [type, setType] = useState(initialType), [partId, setPartId] = useState(String(initialPart?.id || ""));
  const [error, setError] = useState(""), [submitting, setSubmitting] = useState(false); const dialogRef = useDialog(onClose);
  useEffect(() => { api<{ parts: Part[] }>("/api/parts").then(r => { setParts(r.parts); if (!partId && r.parts[0]) setPartId(String(r.parts[0].id)); }).catch(e => setError(e.message)); }, []);
  const selected = parts.find(p => String(p.id) === partId) || initialPart;
  const now = new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
  const submit = async (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); setSubmitting(true); setError(""); const f = new FormData(e.currentTarget); try { await api("/api/movements", { method: "POST", body: JSON.stringify({ partId: f.get("partId"), type, quantity: f.get("quantity"), occurredAt: f.get("occurredAt"), note: f.get("note") }) }); onSaved(); } catch (err) { setError(err instanceof Error ? err.message : "記録できませんでした。"); } finally { setSubmitting(false); } };
  return <dialog ref={dialogRef} className="dialog movement-dialog" aria-labelledby="movement-dialog-title"><form onSubmit={submit}><div className="dialog-head"><div><p className="eyebrow">STOCK MOVEMENT</p><h2 id="movement-dialog-title">入出庫を記録</h2></div><button type="button" className="icon-button" onClick={onClose} aria-label="閉じる"><X /></button></div>{error && <div className="form-error" role="alert"><AlertTriangle />{error}</div>}<fieldset className="segment"><legend>種別</legend><label className={type === "IN" ? "selected" : ""}><input type="radio" name="type" value="IN" checked={type === "IN"} onChange={() => setType("IN")} /><ArrowDownToLine />入庫</label><label className={type === "OUT" ? "selected out" : ""}><input type="radio" name="type" value="OUT" checked={type === "OUT"} onChange={() => setType("OUT")} /><ArrowUpFromLine />出庫</label></fieldset><label>部品 <span aria-hidden="true">*</span><select name="partId" value={partId} onChange={e => setPartId(e.target.value)} required>{!parts.length && initialPart && <option value={initialPart.id}>{initialPart.model_number} — {initialPart.name}</option>}{parts.map(p => <option value={p.id} key={p.id}>{p.model_number} — {p.name}</option>)}</select></label>{selected && <div className="selected-stock"><span>現在庫</span><strong>{number.format(Number(selected.stock))} 点</strong><small>{selected.location || "保管場所未設定"}</small></div>}<div className="form-grid"><label>数量 <span aria-hidden="true">*</span><input name="quantity" type="number" inputMode="numeric" min="1" step="1" defaultValue="1" required /></label><label>日時 <span aria-hidden="true">*</span><input name="occurredAt" type="datetime-local" defaultValue={now} required /></label><label className="full">メモ<textarea name="note" rows={3} maxLength={500} placeholder="用途、案件名、伝票番号など" /></label></div><div className="dialog-actions"><button type="button" className="button ghost" onClick={onClose}>キャンセル</button><button className={`button ${type === "IN" ? "primary" : "danger-button"}`} disabled={submitting || !partId}>{submitting ? "記録中…" : `${type === "IN" ? "入庫" : "出庫"}を記録`}</button></div></form></dialog>;
}

function useDialog(onClose: () => void) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const el = ref.current; el?.showModal(); const cancel = (e: Event) => { e.preventDefault(); onClose(); }; el?.addEventListener("cancel", cancel); return () => el?.removeEventListener("cancel", cancel); }, [onClose]);
  return ref;
}

function Empty({ icon, title, body, action }: { icon: ReactNode; title: string; body: string; action?: ReactNode }) { return <div className="empty"><span>{icon}</span><h2>{title}</h2><p>{body}</p>{action}</div>; }
function ErrorState({ message }: { message: string }) { return <div className="empty error"><span><AlertTriangle /></span><h2>読み込めませんでした</h2><p>{message}</p></div>; }
function LoadingScreen() { return <main className="loading-screen" aria-busy="true"><span className="brand-mark"><Boxes /></span><p>在庫台帳を準備しています…</p></main>; }
function TableSkeleton() { return <div className="skeleton-list" aria-label="読み込み中" aria-busy="true">{[1, 2, 3, 4].map(i => <span key={i} />)}</div>; }
function DashboardSkeleton() { return <div className="metric-grid skeleton-list" aria-label="読み込み中" aria-busy="true">{[1, 2, 3].map(i => <span key={i} />)}</div>; }
