const dateTimeFormatter = new Intl.DateTimeFormat('ja-JP', {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'Asia/Tokyo',
});

export function formatDateTime(value: Date): string {
  return dateTimeFormatter.format(value);
}

export function formatYen(value: number): string {
  return `¥${value.toLocaleString('ja-JP')}`;
}

export const TRANSACTION_LABEL: Record<string, string> = {
  IN: '入庫',
  OUT: '出庫',
  ADJUST: '棚卸調整',
};

export function transactionBadgeClass(type: string): string {
  if (type === 'IN') return 'bg-emerald-100 text-emerald-800';
  if (type === 'OUT') return 'bg-orange-100 text-orange-800';
  return 'bg-slate-200 text-slate-700';
}

/** 履歴の増減を「+3」「-2」の形で表す。 */
export function signedQuantity(type: string, quantity: number): string {
  if (type === 'ADJUST') return quantity > 0 ? `+${quantity}` : `${quantity}`;
  return type === 'IN' ? `+${quantity}` : `-${quantity}`;
}
