// Turns the web page into the files that ship inside the iPhone app.
import { build } from 'esbuild';
import { readFileSync, writeFileSync, mkdirSync, rmSync, cpSync } from 'node:fs';
let t = readFileSync('src/index.html', 'utf8');
const swap = (from, to) => { if (t.split(from).length !== 2) throw Error('Build: expected exactly one of: ' + String(from).slice(0, 70)); t = t.replace(from, () => to); };
const cut = (from, until, to = '') => { const i = t.indexOf(from), j = t.indexOf(until, i); if (i < 0 || j < 0) throw Error('Build: not found: ' + from); t = t.slice(0, i) + to + t.slice(j); };
swap('width=device-width,initial-scale=1', 'width=device-width,initial-scale=1,viewport-fit=cover');
cut('<link rel="stylesheet"', '<style>', `<script src="native.js"></script>\n<style>
@font-face{font-family:Marcellus;src:url(fonts/marcellus.woff2)}@font-face{font-family:"Red Hat Text";font-weight:300 700;src:url(fonts/redhat.woff2)}@font-face{font-family:"Pinyon Script";src:url(fonts/pinyon.woff2)}
:root{--sat:env(safe-area-inset-top);--sab:env(safe-area-inset-bottom)}html{-webkit-text-size-adjust:100%}body{-webkit-tap-highlight-color:transparent}button,nav a,.logo{-webkit-user-select:none;user-select:none;touch-action:manipulation}
header{padding-top:var(--sat)}@media(max-width:820px){nav{padding-bottom:calc(8px + var(--sab))!important}body{padding-bottom:calc(76px + var(--sab))!important}.sum{bottom:calc(60px + var(--sab))!important}#toast{bottom:calc(88px + var(--sab))!important}}
#intro{padding-top:calc(24px + var(--sat))!important;padding-bottom:calc(24px + var(--sab))!important}#dlg{max-height:calc(100dvh - var(--sat) - var(--sab) - 24px)!important}
</style>
`);
// the comparison with other apps stays on the web: it names competitors
cut("const A='https://apps.apple.com/us/app/',R=[", 'const look=async', '');
swap("loaded||v==='reviews'?", 'loaded?');
cut(' <a href="#reviews"', '<br>Created by');
swap('Nixt keeps your list private to you.', 'Nixt keeps your list on this iPhone.');
rmSync('www', { recursive: true, force: true }); mkdirSync('www');
writeFileSync('www/index.html', t);
cpSync('src/fonts', 'www/fonts', { recursive: true });
await build({ entryPoints: ['src/native.js'], bundle: true, minify: true, target: 'safari15', outfile: 'www/native.js' });
console.log('Built www');
