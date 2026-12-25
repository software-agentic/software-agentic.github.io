'use client';

import { useFormStatus } from 'react-dom';

export function SubmitButton({
  children,
  variant = 'primary',
  className = '',
}: {
  children: React.ReactNode;
  variant?: 'primary' | 'secondary' | 'danger';
  className?: string;
}): React.ReactElement {
  const { pending } = useFormStatus();
  const styles = {
    primary: 'bg-slate-900 text-white hover:bg-slate-700',
    secondary: 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-100',
    danger: 'border border-red-300 bg-white text-red-600 hover:bg-red-50',
  }[variant];

  return (
    <button
      type="submit"
      disabled={pending}
      className={`tap-target rounded-lg px-4 text-sm font-semibold transition disabled:opacity-50 ${styles} ${className}`}
    >
      {pending ? '処理中…' : children}
    </button>
  );
}

export function ErrorMessage({ message }: { message?: string }): React.ReactElement | null {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
      {message}
    </p>
  );
}

export function Field({
  label,
  name,
  required = false,
  type = 'text',
  defaultValue,
  placeholder,
  inputMode,
  min,
  hint,
  autoComplete,
  pattern,
}: {
  label: string;
  name: string;
  required?: boolean;
  type?: string;
  defaultValue?: string | number;
  placeholder?: string;
  inputMode?: 'text' | 'numeric' | 'decimal';
  min?: number;
  hint?: string;
  autoComplete?: string;
  pattern?: string;
}): React.ReactElement {
  const id = `field-${name}`;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-slate-700">
        {label}
        {required && <span className="ml-1 text-red-600">*</span>}
      </label>
      <input
        id={id}
        name={name}
        type={type}
        required={required}
        defaultValue={defaultValue}
        placeholder={placeholder}
        inputMode={inputMode}
        min={min}
        autoComplete={autoComplete}
        pattern={pattern}
        className="tap-target rounded-lg border border-slate-300 bg-white px-3 text-base outline-none focus:border-slate-900 focus:ring-2 focus:ring-slate-900/10"
      />
      {hint && <p className="text-xs text-slate-500">{hint}</p>}
    </div>
  );
}
