export type User = { id: number; username: string; displayName: string; role: "admin" | "member" };

export type Member = {
  id: number;
  username: string;
  display_name: string;
  role: "admin" | "member";
  is_active: number;
  created_at: string;
};

export type Part = {
  id: number;
  model_number: string;
  name: string;
  category: string;
  location: string;
  unit_price: number;
  stock: number;
  reorder_point: number;
  note: string;
};

export type Movement = {
  id: number;
  part_id: number;
  type: "IN" | "OUT";
  quantity: number;
  unit_price_snapshot: number;
  stock_after: number;
  note: string;
  occurred_at: string;
  model_number: string;
  name: string;
  display_name: string;
};

export type Summary = {
  part_count: number;
  total_stock: number;
  inventory_value: number;
  low_stock_count: number;
};
