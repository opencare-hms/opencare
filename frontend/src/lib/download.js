// SPDX-License-Identifier: AGPL-3.0-or-later
import { executeOperation } from "./api.js";

/**
 * Scarica un file protetto (PDF, CSV) riusando il token in memoria.
 * Restituisce il nome del file quando il server lo indica.
 */
export async function downloadFile(path, fallbackName = "documento") {
  const result = await executeOperation({ method: "GET", path });
  if (!result.blob) return null;
  const url = URL.createObjectURL(result.blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = result.filename ?? fallbackName;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
  return anchor.download;
}
