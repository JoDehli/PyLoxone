// Development-only compiler. The resulting module has no runtime imports.
import path from 'node:path';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
const here=path.dirname(fileURLToPath(import.meta.url));
const require=process.env.FRONTEND_NODE_MODULES?createRequire(path.resolve(process.env.FRONTEND_NODE_MODULES,'esbuild/package.json')):createRequire(import.meta.url);
const {build}=require('esbuild');
const out=process.argv[2]?path.resolve(process.argv[2]):path.join(here,'dist/group-control-card.js');
const identity=createHash('sha256');for(const name of fs.readdirSync(path.join(here,'src')).filter(n=>n.endsWith('.js')).sort()){identity.update(name+'\0');identity.update(fs.readFileSync(path.join(here,'src',name)));identity.update('\0');}
await build({define:{__PYLOXONE_UI_BUILD__:JSON.stringify(identity.digest('hex'))},absWorkingDir:path.resolve(here,'../../..'),entryPoints:[path.join(here,'src/group-control-card.js')],outfile:out,bundle:true,format:'esm',target:'es2022',minify:false,legalComments:'inline'});
console.log(out);
