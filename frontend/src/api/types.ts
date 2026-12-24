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
  profile: Record<string, any>; files: FileEntry[]; settings: Record<string, any>; results_index: { rotation?: { method: string; file_ids: string[] } };
}
export interface SessionView {
  session: Session; settings_schemas: Record<string, JsonSchema>; stale: string[];
  settings_effective: Record<string, Record<string, any>>;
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

export interface JobEvent { id: string; step: string; state: "queued" | "running" | "done" | "error" | "cancelled"; progress: number; message: string; error: { message: string; detail: string | null } | null; result?: any }
export interface SpectraAverage {
  file_id: string; freqs_hz: number[]; power: (number | null)[]; center_freq: number; sample_rate: number; times_s: number[]; cache_hit: boolean; stale: boolean;
  masks: { edge_ok: boolean[]; dc_ok: boolean[]; spur_ok: boolean[]; usable: boolean[] };
  rfi: { rows_kept: boolean[]; clipped_per_row: number[]; clipped_per_channel: number[]; flagged_fraction: number };
  flags: Flag[]; settings: Record<string, any>;
}
export interface Diagnostic {
  offset_khz: (number | null)[]; ratio: (number | null)[]; step: number | null; ripple: { period_khz: number | null; amplitude: number | null };
  suggested_spurs_khz: [number, number][]; flags: Flag[]; hot_id: string; cold_id: string;
  dc_table: { id: string; name: string; l_deg: number; v_dc_lsr_kms: number; dc_in_emission: boolean; spurs: { offset_khz: [number, number]; v_lsr_kms: [number, number] }[] }[];
}
export interface CalibrationView {
  freqs_hz: number[]; valid: boolean[]; gain: (number | null)[]; t_rx: (number | null)[]; hot_smooth: (number | null)[]; cold_raw: (number | null)[]; cold_ref: (number | null)[];
  cold_smooth: (number | null)[]; cold_hi_mask: boolean[]; t_rx_median: number; y_factor: number; t_hot: number; t_cold: number; hot_id: string; cold_id: string;
  sensitivity: { label: string; t_hot_k: number; t_cold_k: number; peak_k: number; d_peak_k: number }[] | null;
  flags: Flag[]; provenance: Record<string, any>; settings: Record<string, any>; stale: boolean;
}
export interface LineComponent { amp: number; v: number; v_err: number; sig: number; coverage: number; flags: Flag[] }
export interface LineView {
  file_id: string; l_deg: number; v: (number | null)[]; T_cal: (number | null)[]; baseline: (number | null)[]; T_line: (number | null)[]; T_smooth: (number | null)[];
  usable: boolean[]; base_mask: boolean[]; windows: [number, number][]; baseline_width_kms: number; rms_k: number; rms_unsmoothed_k: number;
  emission_vrange: [number, number]; emission_verified: boolean; v_dc: number;
  summary: { peak_k: number; v_peak_kms: number; integral_k_kms: number; n_h_cm2: number; assumption: string };
  components: LineComponent[]; flags: Flag[]; provenance: Record<string, any>; stale: boolean;
}

export interface RotationMethod { key: string; title: string; summary: string; valid_l: [number, number][]; recommended_l: [number, number] | null; references: string[]; settings_step: "tangent" | "outer"; presets: Record<string, Record<string, unknown>> }
export interface ReferenceCurve { key: string; label: string; constants: string; valid_r_kpc: [number, number]; citation: string; r_kpc: number[]; theta_kms: number[] }
export interface RotationPoint {
  file_id: string; l_deg: number; b_deg: number; method: string; tracer: "maser" | "stellar" | null; component: number | null; objects: { name: string; r_kpc: number; theta_kms: number }[];
  v_kms: number; v_err_kms: number; sigma_kms: number | null; r_kpc: number; r_lo: number; r_hi: number; theta_kms: number; theta_lo: number; theta_hi: number;
  theta_cat_kms: number | null; theta_cat_lo: number | null; theta_cat_hi: number | null; diff: Record<string, number | null>; flags: string[]; flagged: boolean; constants: string;
}
export interface ExportOptions { outputs: { key: string; file: string; about: string; missing: string | null }[]; stale: string[]; folder: string }
export interface CatalogueObject { name: string; kind: "maser" | "stellar"; l_deg: number; b_deg: number; d_kpc: number; v_cat_kms: number; arm: string; sep_deg: number; component: number | null; unused: string | null }
export interface RotationDetail {
  skipped?: string; level_k?: number; sign?: 1 | -1; edge_threshold?: number | null; window?: [number, number] | null;
  fit?: { v0: number; v0_err: number; sigma: number; amp: number; c: number } | null; objects?: CatalogueObject[];
}
export interface RotationView {
  method: string; file_ids: string[]; constants: { key: string; r0_kpc: number; v0_kms: number; lsr_peculiar_kms: number };
  points: RotationPoint[]; details: Record<string, RotationDetail>; flags: Flag[]; provenance: Record<string, any>; stale: boolean;
}
