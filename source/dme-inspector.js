// Browser worker for local, read-only identification. Never transmit file data.
"use strict";

const MAX_BYTES = 32 * 1024 * 1024;

// Report text found in the file. Short codes such as F30 need a label
// because three-byte matches occur frequently in arbitrary binary data.
const fields = {
  program: /\b(?:PRG|PROGRAM)(?:[ _-]?ID)?[ \t:=#\0_-]{1,8}([A-Z0-9][A-Z0-9._-]{2,30}[A-Z0-9])\b/gi,
  calibration: /\bCAL(?:IBRATION)?[ _-]?ID[ \t:=#\0_-]{1,8}([A-Z0-9][A-Z0-9._-]{2,30}[A-Z0-9])\b/gi,
  engine: /\b(?:ENGINE(?:[ _-]?CODE)?|MOTOR|MOTORTYP)[ \t:=#\0_-]{1,8}([BNS][0-9]{2}[A-Z0-9]{0,7})\b|\b([BNS][0-9]{2}[ABCD][0-9]{2}[A-Z][0-9])\b/gi,
  chassis: /\b(?:CHASSIS|BAUREIHE|SERIES)[ \t:=#\0_-]{1,8}([EFGIU][0-9]{2,3})\b/gi,
  generation: /\bGEN(?:ERATION)?[ \t:=#\0_-]{0,8}([1-2])\b/gi,
  controller: /\b((?:MG1|MD1)[A-Z]{2}[0-9]{3}|MEVD17(?:\.[A-Z0-9]{1,2}){1,3})\b/gi
};

function readLabels(bytes) {
  const values = Object.fromEntries(Object.keys(fields).map(key => [key, new Set()]));
  const decoder = new TextDecoder("latin1");
  const block = 256 * 1024;
  for (let start = 0; start < bytes.length; start += block) {
    // Carry a complete label and value across chunk boundaries. Never
    // accept a token truncated at either end of an interior chunk.
    const text = decoder.decode(bytes.subarray(Math.max(0, start - 1), start + block + 96));
    for (const [key, pattern] of Object.entries(fields)) {
      const unique = values[key];
      if (unique.size >= 4) continue;
      for (const match of text.matchAll(pattern)) {
        const position = match.index - (start ? 1 : 0);
        if (position < 0 || position >= block) continue;
        const value = (match[1] || match[2]).toUpperCase();
        if ((key === "program" || key === "calibration") &&
            (!/[0-9]/.test(value) || /^[A-HJ-NPR-Z0-9]{17}$/.test(value))) continue;
        unique.add(value);
        if (unique.size >= 4) break;
      }
    }
  }
  return Object.fromEntries(Object.entries(values).map(([key, set]) => [key, [...set]]));
}

async function inspect(file) {
  if (!/\.(bin|ori|irom)$/i.test(file.name)) throw Error("Choose a .bin, .ori or .irom file.");
  if (!file.size) throw Error("This file is empty. Choose another file.");
  if (file.size > MAX_BYTES) throw Error("Choose a file no larger than 32 MiB.");
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (bytes.length !== file.size) throw Error("File size changed. Choose the file again.");
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  const sha256 = [...new Uint8Array(hash)].map(b => b.toString(16).padStart(2, "0")).join("");
  return {bytes: bytes.length, sha256, labels: readLabels(bytes)};
}

if (typeof module !== "undefined") {
  module.exports = {inspect};
} else {
  self.onmessage = async ({data}) => {
    try {
      self.postMessage({report: await inspect(data)});
    } catch (error) {
      self.postMessage({error: error instanceof DOMException ? "Could not read the file. Choose it again." : error.message});
    }
  };
}
