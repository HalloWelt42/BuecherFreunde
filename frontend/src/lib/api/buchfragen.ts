// Fragen an ein Buch (BF-151)
import { del, get, post } from "./client";
import type { Buchfrage } from "../typen";

export const ladeBuchfragen = (buch: number): Promise<Buchfrage[]> => get(`/api/books/${buch}/fragen`);
export const stelleBuchfrage = (buch: number, frage: string): Promise<Buchfrage> => post(`/api/books/${buch}/fragen`, { frage });
export const loescheBuchfrage = (buch: number, id: string): Promise<void> => del(`/api/books/${buch}/fragen/${id}`);
