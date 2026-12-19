// Hand-written mirrors of the server models (spec 00 section 6). To be generated from the OpenAPI schema later.
export type Level = "info" | "warning" | "error";
export type Role = "sky" | "hot" | "cold" | "excluded" | "unknown";

export interface Flag { code: string; level: Level; message: string; step: string; target: string | null; data: Record<string, unknown> }
export interface IQHeader { sample_rate: number; center_freq: number; start_time: string; duration_s: number; n_samples: number; bits: number; crc_ok: boolean | null; time_source: string }
export interface FileEntry {
  id: string; path: string; reader: string; header: IQHeader; name_fields: Record<string, unknown>;
  role: Role; alt_deg: number | null; az_deg: number | null; user_overrides: Record<string, unknown>; flags: Flag[];
}
export interface Selection { hot_id: string | null; cold_id: string | null; hot_candidates: string[]; cold_candidates: string[]; flags: Flag[] }
export interface Session {
  schema_version: number; app_version: string; data_dir: string; workspace_dir: string;
  profile: Record<string, any>; files: FileEntry[]; settings: Record<string, any>;
}
export interface SessionView {
  session: Session; settings_schemas: Record<string, JsonSchema>; stale: string[];
  constants: Record<string, [number, number]>; missing_files: string[]; skipped?: { path: string; reason: string }[];
}
export interface JsonSchema { properties?: Record<string, SchemaProp>; [k: string]: unknown }
export interface SchemaProp { title?: string; description?: string; type?: string; enum?: string[]; default?: unknown; anyOf?: { type?: string }[]; minimum?: number; maximum?: number; exclusiveMinimum?: number }

export interface Footprint { radius_deg: number; l_deg: number[]; b_deg: number[]; ra_deg: number[]; dec_deg: number[] }
export interface PointingResult {
  file_id: string; role: string; alt_deg: number; az_deg: number; time_mid: string;
  summary: { ra_deg: number; dec_deg: number; ra_hms: string; dec_dms: string; l_deg: number; b_deg: number; lst_hours: number; hour_angle_deg: number; airmass: number };
  lsr: { barycentric_kms: number; solar_kms: number; total_kms: number; frame: string };
  tangent: { usable: boolean; r_tangent_kpc: number };
  footprint: Footprint;
  bodies: Record<"sun" | "moon", { alt_deg: number; az_deg: number; ra_deg: number; dec_deg: number; separation_deg?: number; gaussian_rel_gain_db?: number }>;
  track: { l_deg: number[]; b_deg: number[] } | null;
  flags: Flag[]; provenance: Record<string, any>;
}
export interface SkyContext { time: string; bodies: PointingResult["bodies"]; galactic_plane: { l_deg: number[]; alt_deg: number[]; az_deg: number[] }; horizon: { az_deg: number[]; l_deg: number[]; b_deg: number[] } }
export interface FsList { path: string; parent: string | null; dirs: { name: string; path: string }[]; files: { name: string; path: string; size: number }[] }
export interface ApiErrorBody { error_code: string; message: string; detail: string | null; step: string | null; target: string | null }
