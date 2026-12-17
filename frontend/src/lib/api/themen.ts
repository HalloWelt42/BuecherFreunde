// Themen-Sammlungen (BF-153)
import { get, post, put } from "./client";
import type { Themenstand } from "../typen";

export const ladeThemen = (): Promise<Themenstand> => get("/api/themen");
export const uebernehmeThemen = (): Promise<{ uebernommen: number; stand: Themenstand }> => post("/api/themen/uebernehmen", {});
export const schalteThemenAutomatik = (an: boolean): Promise<Themenstand> => put("/api/themen/automatisch", { an });
export const ordneThemen = (): Promise<Themenstand> => post("/api/themen/ordnen", {});
