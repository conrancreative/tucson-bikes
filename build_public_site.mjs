// Publish just the public theft entry and its dependency graph to GitHub Pages.
import {copyFileSync,mkdirSync,readFileSync,rmSync} from 'node:fs'
import {dirname} from 'node:path'
const manifest=JSON.parse(readFileSync('dist/.vite/manifest.json','utf8'))
const files=new Set(['index.html','quiet-basemap.js','shared/common.js','robots.txt','sitemap.xml','og-image.png','_headers'])
function include(key){
  const entry=manifest[key]
  if(files.has(entry.file))return
  files.add(entry.file)
  for(const file of [...entry.css||[],...entry.assets||[]])files.add(file)
  for(const dep of [...entry.imports||[],...entry.dynamicImports||[]])include(dep)
}
include('index.html')
rmSync('build/pages',{recursive:true,force:true})
for(const name of files){
  mkdirSync(dirname('build/pages/'+name),{recursive:true})
  copyFileSync('dist/'+name,'build/pages/'+name)
}
