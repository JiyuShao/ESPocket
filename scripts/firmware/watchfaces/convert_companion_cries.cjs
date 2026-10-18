// Offline only. Requires Playwright and Chrome; no downloads or firmware decoder.
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

async function main() {
  if (process.argv.length !== 3) throw new Error('Usage: node convert_companion_cries.cjs <new-output-directory>');
  const output = path.resolve(process.argv[2]);
  fs.mkdirSync(output, { recursive: false });
  const input = path.resolve(__dirname, '../../../firmware/components/shell_circular/resources/companions');
  const manifest = JSON.parse(fs.readFileSync(path.join(input, 'inputs.json')));
  if (manifest.schema !== 2 || manifest.pcm_channels !== 1 || manifest.pcm_sample_rate !== 16000)
    throw new Error('Expected reviewed 16 kHz mono inputs');
  if (manifest.voice_policy !== 'reviewed_character_voices_only')
    throw new Error('Expected reviewed character voice policy');
  const browser = await chromium.launch({ headless: true, channel: 'chrome' });
  try {
    const page = await browser.newPage();
    for (const item of manifest.faces) {
      for (const prefix of ['', ...(item.feed_cry_path ? ['feed_'] : [])]) {
      if (item[`${prefix}cry_kind`] !== 'character_voice' || !item[`${prefix}cry_language`] ||
          !item[`${prefix}cry_source`] || item[`${prefix}cry_source`].includes('/PokeAPI/cries@'))
        throw new Error(`Unreviewed or electronic voice source: ${item.id} ${prefix}`);
      const gain = item[`${prefix}cry_gain`] ?? 1;
      if (!Number.isFinite(gain) || gain <= 0 || gain > 8)
        throw new Error(`Invalid reviewed voice gain: ${item.id}`);
      const cry = fs.readFileSync(path.join(input, item[`${prefix}cry_path`]));
      if (crypto.createHash('sha256').update(cry).digest('hex') !== item[`${prefix}cry_sha256`])
        throw new Error(`Source hash mismatch: ${item.id}`);
      const samples = await page.evaluate(async ({ encoded, gain }) => {
        const input = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
        const decoder = new OfflineAudioContext(1, 1, 16000);
        const decoded = await decoder.decodeAudioData(input.buffer);
        if (!decoded.length || decoded.length > 48000) throw new Error('Cry exceeds three seconds');
        const renderer = new OfflineAudioContext(1, decoded.length, 16000);
        const source = renderer.createBufferSource(); source.buffer = decoded;
        source.connect(renderer.destination); source.start();
        const result = await renderer.startRendering();
        const mono = result.getChannelData(0);
        const values = [];
        for (const v of mono) {
          if (gain !== 1 && Math.abs(v * gain) > 1) throw new Error('Reviewed voice gain clips source');
          values.push(Math.round(Math.max(-1, Math.min(1, v * gain)) * 16000));
        }
        return values;
      }, { encoded: cry.toString('base64'), gain });
      const pcm = Buffer.alloc(samples.length * 2);
      samples.forEach((value, index) => pcm.writeInt16LE(value, index * 2));
      if (!pcm.length || pcm.length > 96000 || pcm.length % 2) throw new Error('Invalid PCM bounds');
      fs.writeFileSync(path.join(output, `${item.id}${prefix ? '-feed' : ''}.pcm`), pcm);
      const hash = crypto.createHash('sha256').update(pcm).digest('hex');
      console.log(`${item.enName}${prefix ? ' feed' : ''}: ${pcm.length} bytes, SHA-256 ${hash}, matches committed=${hash === item[`${prefix}pcm_sha256`]}`);
      }
    }
  } finally { await browser.close(); }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
