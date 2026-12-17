// Render the exact Objaverse GLBs in an Issue #204 inventory without using preview pixels.
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const fs = require('node:fs/promises');
const path = require('node:path');

const pixels = 512;
const origin = 'http://issue204.test';
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');

async function render(page, asset, meshSha) {
    const angle = Number.parseInt(sha256(`204:camera:${asset}`).slice(0, 8), 16) % 360;
    const data = await page.evaluate(async ({ asset, meshSha, angle, pixels }) => {
        const THREE = await import('/three/build/three.module.js');
        const { GLTFLoader } = await import('/three/examples/jsm/loaders/GLTFLoader.js');
        const { DRACOLoader } = await import('/three/examples/jsm/loaders/DRACOLoader.js');
        const draco = new DRACOLoader().setDecoderPath('/three/examples/jsm/libs/draco/');
        const gltf = await new GLTFLoader().setDRACOLoader(draco).loadAsync(`/mesh/${asset}.glb?sha=${meshSha}`);
        draco.dispose();

        const object = gltf.scene;
        const bounds = new THREE.Box3().setFromObject(object);
        const sphere = bounds.getBoundingSphere(new THREE.Sphere());
        if (!Number.isFinite(sphere.radius) || sphere.radius <= 0) throw Error('empty_object');
        object.position.sub(sphere.center);

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0xe3e5e9);
        scene.add(object, new THREE.HemisphereLight(0xffffff, 0xb1b5be, 2));
        const light = new THREE.DirectionalLight(0xffffff, 2);
        light.position.set(3, 6, 4);
        scene.add(light);

        const camera = new THREE.PerspectiveCamera(36, 1, sphere.radius / 100, sphere.radius * 20);
        const azimuth = THREE.MathUtils.degToRad(angle);
        const elevation = THREE.MathUtils.degToRad(23);
        const distance = 1.12 * sphere.radius / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2));
        camera.position.set(Math.cos(elevation) * Math.sin(azimuth), Math.sin(elevation),
            Math.cos(elevation) * Math.cos(azimuth)).multiplyScalar(distance);
        camera.lookAt(0, 0, 0);

        const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
        try {
            renderer.setPixelRatio(1);
            renderer.setSize(pixels, pixels, false);
            renderer.toneMapping = THREE.ACESFilmicToneMapping;
            renderer.render(scene, camera);
            return renderer.domElement.toDataURL('image/png');
        } finally {
            renderer.dispose();
            renderer.forceContextLoss();
        }
    }, { asset, meshSha, angle, pixels });
    return { png: Buffer.from(data.split(',')[1], 'base64'), angle };
}

async function main() {
    const [inventoryPath, meshRoot, output, threePath, playwrightPath, browserPath] = process.argv.slice(2);
    assert(browserPath, 'Usage: node render_issue204_views.cjs INVENTORY MESH_DIR OUTPUT THREE_DIR PLAYWRIGHT_DIR CHROME');
    const threeRoot = path.resolve(threePath);
    const threeVersion = JSON.parse(await fs.readFile(path.join(threeRoot, 'package.json'))).version;
    assert.equal(threeVersion, '0.170.0');
    const { chromium } = require(path.resolve(playwrightPath));
    const playwrightVersion = require(path.resolve(playwrightPath, 'package.json')).version;
    const inventory = JSON.parse(await fs.readFile(inventoryPath, 'utf8'));
    const rows = inventory.queries ?? inventory.recorded;
    await fs.mkdir(output);

    const browser = await chromium.launch({ executablePath: browserPath,
        args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
    try {
        const context = await browser.newContext({ serviceWorkers: 'block' });
        const report = { three: threeVersion, playwright: playwrightVersion, chrome: browser.version(),
            node: process.version, renderer_sha256: sha256(await fs.readFile(__filename)), records: [] };
        await context.route('**/*', async route => {
            const url = new URL(route.request().url());
            if (url.origin !== origin) return route.abort();
            if (url.pathname === '/') return route.fulfill({ contentType: 'text/html',
                body: '<script type="importmap">{"imports":{"three":"/three/build/three.module.js"}}</script>' });
            if (/^\/mesh\/[a-f0-9]{32}\.glb$/.test(url.pathname)) {
                const mesh = await fs.readFile(path.join(meshRoot, path.posix.basename(url.pathname)));
                if (sha256(mesh) !== url.searchParams.get('sha')) return route.abort();
                return route.fulfill({ contentType: 'model/gltf-binary', body: mesh });
            }
            if (/^\/three\/(build|examples\/jsm)\/[\w./-]+$/.test(url.pathname)) {
                const member = path.resolve(threeRoot, url.pathname.slice('/three/'.length));
                if (member.startsWith(`${threeRoot}${path.sep}`)) return route.fulfill({ path: member });
            }
            return route.abort();
        });

        for (const row of rows.filter(record => record.mesh_sha256)) {
            assert.match(row.source_id, /^[a-f0-9]{32}$/);
            const page = await context.newPage();
            try {
                await page.goto(origin);
                const { png, angle } = await render(page, row.source_id, row.mesh_sha256);
                const querySha = sha256(png);
                if (row.query_sha256 && querySha !== row.query_sha256) throw Error('locked_query_sha256_mismatch');
                await fs.writeFile(path.join(output, `${row.source_id}.png`), png, { flag: 'wx' });
                report.records.push({ source_id: row.source_id, azimuth_deg: angle, query_sha256: querySha });
                console.log(`${row.source_id} OK ${angle}° ${png.length} bytes`);
            } catch (error) {
                report.records.push({ source_id: row.source_id, error: error.message });
                console.error(`${row.source_id} ${error.message}`);
                process.exitCode = 1;
            } finally {
                await page.close();
            }
            await fs.writeFile(path.join(output, 'render.json'), `${JSON.stringify(report, null, 2)}\n`);
        }
    } finally {
        await browser.close();
    }
}

main().catch(error => {
    console.error(error.message);
    process.exitCode = 1;
});
