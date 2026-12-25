// Kann dieses Profil Textstellen in Klartext übernehmen (HELF-685)? Ohne die Antwort oder ohne Anschluss gibt es die Taste nicht.
import { beiProfilWechsel } from "../api/client";
import { ladeStand } from "../api/textstellen";
import { ich } from "./ich.svelte";

class Textstellenstand {
  bereit = $state(false);
  #gefragt = false;

  constructor() {
    beiProfilWechsel(() => {
      this.bereit = false;
      this.#gefragt = false;
    });
  }

  /** Einmal je Profil; scheitert es, fragt das nächste Öffnen neu. */
  async pruefe(): Promise<void> {
    if (this.#gefragt || !ich.darf("markierungen")) return;
    this.#gefragt = true;
    try {
      this.bereit = (await ladeStand()).bereit;
    } catch {
      this.#gefragt = false;
    }
  }
}

export const textstellen = new Textstellenstand();
