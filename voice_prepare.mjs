// Official LumReels Voice Studio reference preparation, no external transmission.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
const [lumreels, source, output, consent] = process.argv.slice(2);
if (!lumreels || !source || !output || consent !== "--consent")
  throw new Error(
    "Usage: voice_prepare <LumReels> <authorized sample> <output.json> --consent (owner/speaker permission required)",
  );
const { prepareClone } = await import(
  pathToFileURL(path.join(lumreels, "engine/audio/voice-clone.mjs")).href
);
const { cloneDir } = await import(
  pathToFileURL(path.join(lumreels, "engine/audio/voice-store.mjs")).href
);
const m = await prepareClone({
  src: source,
  filename: path.basename(source),
  name: "Narrator",
  consent: true,
});
const id = m.id;
if (!id) throw new Error("Voice Studio did not return voice id");
fs.writeFileSync(
  output,
  JSON.stringify(
    { id, reference: path.join(cloneDir(id), "ref.wav"), ref: m.ref },
    null,
    2,
  ),
);
