import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'

const API = (import.meta as any).env.VITE_API ?? `${location.protocol}//${location.hostname}:8787`
const defId = 'cabinet'

const log = (msg: string) => {
  const el = document.getElementById('log')!
  el.textContent = msg
}

async function toJSON(r: Response) {
  try { return await r.json() } catch {
    const t = await r.text();
    throw new Error(`Bad JSON: ${r.url} status=${r.status} body≈${t.slice(0,120)}`)
  }
}

async function getParams() {
  const r = await fetch(`${API}/definitions/${defId}/parameters`)
  if (!r.ok) throw new Error('param schema failed')
  return toJSON(r)
}

function buildSliders(schema: any, onChange: (p: Record<string,number>)=>void) {
  const div = document.getElementById('sliders')!
  div.innerHTML = ''
  const p: Record<string,number> = {}
  schema.parameters.forEach((s: any) => {
    p[s.name] = s.default
    const wrap = document.createElement('div')
    const label = document.createElement('label')
    label.textContent = `${s.name} (${s.unit || ''}): `
    const val = document.createElement('span')
    val.textContent = String(s.default)
    val.style.minWidth = '40px'
    val.style.display = 'inline-block'
    val.style.textAlign = 'right'
    const input = document.createElement('input')
    input.type = 'range'; (input as any).min = s.min; (input as any).max = s.max; (input as any).step = s.step; (input as any).value = s.default
    input.oninput = () => {
      p[s.name] = Number((input as any).value); val.textContent = (input as any).value
      debounced(onChange)(p)
    }
    wrap.append(label, val, input)
    div.appendChild(wrap)
  })
  onChange(p) // 初期描画
}

let debounceTimer: any
function debounced(fn: Function, ms = 180) {
  return (...args: any[]) => {
    clearTimeout(debounceTimer)
    debounceTimer = setTimeout(() => fn(...args), ms)
  }
}

// three.js セットアップ
const scene = new THREE.Scene()
scene.add(new THREE.AmbientLight(0xffffff, 1.0))
const camera = new THREE.PerspectiveCamera(60, window.innerWidth/window.innerHeight, 0.01, 100)
camera.position.set(1.2, 0.8, 1.4)
const renderer = new THREE.WebGLRenderer({ antialias: true })
renderer.setSize(window.innerWidth, window.innerHeight)
document.body.appendChild(renderer.domElement)
const grid = new THREE.GridHelper(10, 10)
scene.add(grid)

const loader = new GLTFLoader()
let current: THREE.Object3D | null = null

function animate() {
  requestAnimationFrame(animate)
  renderer.render(scene, camera)
}
animate()

async function createVariant(params: Record<string,number>) {
  log('creating...')
  const r = await fetch(`${API}/definitions/${defId}/variants`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': 'Bearer dev-token-123'
    },
    body: JSON.stringify({ parameters: params, format: 'glb' })
  })
  if (r.status === 202) {
    const j = await toJSON(r)
    return await pollVariant(j.variantId)
  } else {
    const j = await toJSON(r)
    return j
  }
}

async function pollVariant(id: string) {
  for (let i=0;i<60;i++){
    const r = await fetch(`${API}/variants/${id}`)
    const j = await toJSON(r)
    if (j.state === 'completed') return j
    await new Promise(s=>setTimeout(s, 500))
  }
  throw new Error('timeout')
}

async function loadMesh(url: string) {
  return new Promise<void>((resolve, reject) => {
    loader.load(`${API}${url}`, (gltf) => {
      if (current) { scene.remove(current) }
      current = gltf.scene
      scene.add(current!)
      log('done')
      resolve()
    }, undefined, (e) => { console.error(e); reject(e) })
  })
}

getParams().then(schema => {
  buildSliders(schema, async (p) => {
    try {
      const { links } = await createVariant(p)
      await loadMesh(links.mesh)
    } catch (e:any) { log(e?.message || String(e)) }
  })
}).catch(e => log(e?.message || String(e)))
