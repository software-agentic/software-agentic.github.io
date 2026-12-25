'use client';

import { useActionState, useId, useState } from 'react';

import {
  createUser,
  resetUserPassword,
  setUserActive,
  updateUser,
  type UserFormState,
} from '@/app/actions/users';
import { ErrorMessage, Field, SubmitButton } from '@/components/ui';
import { formatDateTime } from '@/lib/format';

export type AdminUser = {
  id: string;
  loginId: string;
  name: string;
  role: 'ADMIN' | 'MEMBER';
  active: boolean;
  mustChangePassword: boolean;
  lastLoginAt: string | null;
  transactionCount: number;
};

/** 発行された初期パスワードの表示（管理者がこの場で控えて本人に伝える）。 */
function IssuedPassword({
  issued,
}: {
  issued: { loginId: string; password: string };
}): React.ReactElement {
  return (
    <div role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900">
      <p className="font-semibold">初期パスワードを発行しました。</p>
      <p className="mt-1">
        ログイン ID: <code className="font-mono">{issued.loginId}</code>
        <br />
        パスワード: <code className="font-mono text-base">{issued.password}</code>
      </p>
      <p className="mt-1 text-xs">
        この画面を離れると二度と表示できません。本人に伝えてください（初回ログイン時に変更を求められます）。
      </p>
    </div>
  );
}

function RoleSelect({ defaultValue }: { defaultValue?: 'ADMIN' | 'MEMBER' }): React.ReactElement {
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-slate-700">
        権限
      </label>
      <select
        id={id}
        name="role"
        defaultValue={defaultValue ?? 'MEMBER'}
        className="tap-target rounded-lg border border-slate-300 bg-white px-3 text-base"
      >
        <option value="MEMBER">一般（入出庫・部品登録ができる）</option>
        <option value="ADMIN">管理者（利用者の管理もできる）</option>
      </select>
    </div>
  );
}

export function CreateUserForm(): React.ReactElement {
  const [state, formAction] = useActionState<UserFormState, FormData>(createUser, {});

  return (
    <form action={formAction} className="flex flex-col gap-4">
      <Field
        label="ログイン ID"
        name="loginId"
        required
        placeholder="yamada"
        autoComplete="off"
        hint="半角英数字と . _ - が使えます（3 文字以上）"
      />
      <Field label="名前" name="name" required placeholder="山田 太郎" hint="入出庫履歴に残る表示名です" />
      <RoleSelect />
      <ErrorMessage message={state.error} />
      {state.issuedPassword && <IssuedPassword issued={state.issuedPassword} />}
      <SubmitButton className="w-full">追加する</SubmitButton>
    </form>
  );
}

export function UserRow({ user, isSelf }: { user: AdminUser; isSelf: boolean }): React.ReactElement {
  const [editing, setEditing] = useState(false);
  const [editState, editAction] = useActionState<UserFormState, FormData>(
    updateUser.bind(null, user.id),
    {},
  );
  const [resetState, resetAction] = useActionState<UserFormState, FormData>(
    resetUserPassword.bind(null, user.id),
    {},
  );
  const [activeState, activeAction] = useActionState<UserFormState, FormData>(
    setUserActive.bind(null, user.id, !user.active),
    {},
  );

  return (
    <div data-testid={`user-${user.loginId}`} className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="flex items-center gap-1.5 font-semibold text-slate-900">
            <span className="truncate">{user.name}</span>
            {user.role === 'ADMIN' && (
              <span className="rounded bg-slate-900 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                管理者
              </span>
            )}
            {!user.active && (
              <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
                利用停止
              </span>
            )}
            {isSelf && (
              <span className="rounded bg-sky-100 px-1.5 py-0.5 text-[10px] font-semibold text-sky-800">
                自分
              </span>
            )}
          </p>
          <p className="truncate text-xs text-slate-500">
            {user.loginId} ・ 記録 {user.transactionCount} 件
          </p>
          <p className="text-xs text-slate-400">
            {user.lastLoginAt ? `最終ログイン ${formatDateTime(new Date(user.lastLoginAt))}` : '未ログイン'}
            {user.mustChangePassword && ' ・ 初期パスワードのまま'}
          </p>
        </div>
        <button
          type="button"
          onClick={() => setEditing((current) => !current)}
          aria-expanded={editing}
          className="shrink-0 rounded-md border border-slate-300 px-2 py-1 text-xs text-slate-600"
        >
          {editing ? '閉じる' : '編集'}
        </button>
      </div>

      {editing && (
        <div className="mt-3 flex flex-col gap-4 border-t border-slate-100 pt-3">
          <form action={editAction} className="flex flex-col gap-3">
            <Field label="ログイン ID" name="loginId" required defaultValue={user.loginId} autoComplete="off" />
            <Field label="名前" name="name" required defaultValue={user.name} />
            <RoleSelect defaultValue={user.role} />
            <ErrorMessage message={editState.error} />
            {editState.ok && (
              <p role="status" className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
                保存しました。
              </p>
            )}
            <SubmitButton>保存する</SubmitButton>
          </form>

          <div className="flex flex-col gap-2 border-t border-slate-100 pt-3">
            <form action={resetAction}>
              <SubmitButton variant="secondary" className="w-full">
                パスワードを初期化する
              </SubmitButton>
            </form>
            {resetState.error && <ErrorMessage message={resetState.error} />}
            {resetState.issuedPassword && <IssuedPassword issued={resetState.issuedPassword} />}

            {!isSelf && (
              <form action={activeAction}>
                <SubmitButton variant={user.active ? 'danger' : 'secondary'} className="w-full">
                  {user.active ? '利用停止にする' : '利用を再開する'}
                </SubmitButton>
                <ErrorMessage message={activeState.error} />
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
