// Synthetic data only. Run with Node 22+.
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const {inspect} = require("../source/dme-inspector.js");

test("reads explicit labels and hashes the original bytes without changing them", async () => {
  const bytes = Buffer.from("PRG ID: 1234ABCD\0CALID=ABCD0001\0ENGINE=B58B30M1\0CHASSIS=G20\0Generation=2\0MG1CS201\0private notes");
  const file = new File([bytes], "private-name.BIN");
  assert.deepEqual(await inspect(file), {
    bytes: bytes.length,
    sha256: createHash("sha256").update(bytes).digest("hex"),
    labels: {program:["1234ABCD"], calibration:["ABCD0001"], engine:["B58B30M1"],
             chassis:["G20"], generation:["2"], controller:["MG1CS201"]}
  });
  assert.deepEqual(Buffer.from(await file.arrayBuffer()), bytes);
});

test("leaves unknowns empty and ignores filenames, short unlabelled codes and VIN-shaped IDs", async () => {
  const file = new File(["G20 B58 XGEN1 INVALIDMG1CS201 CALID=12345678901234567\0", new Uint8Array(256)], "F30_N55.ori");
  const {labels} = await inspect(file);
  assert.deepEqual(Object.values(labels).flat(), []);
});

test("reads across block boundaries and limits distinct labels", async () => {
  const block = 256 * 1024;
  const data = Buffer.alloc(2 * block + 50);
  data.write("PROGRAM_ID: abcd1234\0gen1\0", block - 4);
  data.write("xMG1CS201\0", 2 * block - 1);
  data.write("series=f20 series=F20 chassis=g20 series=F30 series=F22 series=G22");
  const {labels} = await inspect(new File([data], "example.irom"));
  assert.deepEqual(labels.program, ["ABCD1234"]);
  assert.deepEqual(labels.controller, []);
  assert.deepEqual(labels.generation, ["1"]);
  assert.deepEqual(labels.chassis, ["F20", "G20", "F30", "F22"]);
});

test("rejects wrong file types, empty, oversized and changed files", async () => {
  await assert.rejects(inspect(new File(["x"], "file.bin.txt")), /Choose a .bin/);
  await assert.rejects(inspect(new File([], "file.ori")), /empty/);
  await assert.rejects(inspect({name:"file.bin", size:32 * 1024 * 1024 + 1}), /32 MiB/);
  await assert.rejects(inspect({name:"file.bin", size:1, arrayBuffer:async () => new ArrayBuffer(0)}), /changed/);
});
