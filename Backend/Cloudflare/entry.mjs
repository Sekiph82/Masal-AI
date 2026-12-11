import { DurableObject } from "cloudflare:workers";
import { reserveRelay } from "./relayQuota.mjs";
export { default } from "./worker.mjs";

export class MasalRelayQuota extends DurableObject {
  reserve(limits) { return reserveRelay(this.ctx.storage, limits); }
}
