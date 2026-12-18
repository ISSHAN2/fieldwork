"""Start an isolated, offline renderer using the existing ComfyUI installation."""
import json
import argparse
import os
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent/'campaign-runtime'
INSTALL = Path(os.getenv("FIELDWORK_COMFYUI_INSTALL", "ComfyUI_windows_portable"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('image', 'video'), default='image')
    parser.add_argument('--stop', action='store_true', help='Stop only this owned renderer when its queue is idle')
    args = parser.parse_args()
    available = False
    try:
        with urllib.request.urlopen('http://127.0.0.1:8204/system_stats', timeout=2) as response:
            json.load(response)
        available = True
    except OSError:
        pass
    if not available and (ROOT/'service.json').is_file():
        state = json.loads((ROOT/'service.json').read_text())
        check_alive = 'import psutil,sys; p=psutil.Process(int(sys.argv[1])) if psutil.pid_exists(int(sys.argv[1])) else None; print(int(p is not None and sys.argv[2] in p.cmdline()))'
        result = subprocess.run([str(INSTALL/'python_embeded/python.exe'), '-B', '-c', check_alive, str(state['pid']), str(ROOT)], capture_output=True, text=True, check=True, timeout=10, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.stdout.strip() == '1':
            raise SystemExit('The owned renderer is still starting or not responding. No duplicate started; inspect renderer.log.')
    if args.stop and not available:
        print('No responsive campaign renderer to stop; no unrelated process changed.')
        return
    if available:
        if not (ROOT/'service.json').is_file():
            raise SystemExit('Port 8204 is occupied without an owned service record; no process changed.')
        state = json.loads((ROOT/'service.json').read_text())
        if state.get('mode') == args.mode and not args.stop:
            print('Renderer already available at http://127.0.0.1:8204; no duplicate started.')
            return
        with urllib.request.urlopen('http://127.0.0.1:8204/queue', timeout=3) as response:
            queue = json.load(response)
        if queue.get('queue_running') or queue.get('queue_pending'):
            raise SystemExit('Existing campaign render has work in progress; finish it before switching modes.')
        # Verify command identity using the installed runtime's existing psutil.
        check = 'import psutil,sys; p=psutil.Process(int(sys.argv[1])); a=p.cmdline(); assert sys.argv[2] in a and sys.argv[3] in a, "Refusing to stop an unrelated process"; p.terminate(); p.wait(timeout=15)'
        subprocess.run([str(INSTALL/'python_embeded/python.exe'), '-B', '-c', check, str(state['pid']), str(ROOT), str(INSTALL/'ComfyUI/main.py')], check=True, timeout=20, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if args.stop:
            state['status'] = 'stopped'
            (ROOT/'service.json').write_text(json.dumps(state, indent=2), encoding='utf-8')
            print('Stopped the owned idle campaign renderer; assets and other projects preserved.')
            return
    python = INSTALL/'python_embeded/python.exe'
    entry = INSTALL/'ComfyUI/main.py'
    if not python.is_file() or not entry.is_file():
        raise SystemExit('Existing runtime not found; no installation or download attempted.')
    ROOT.mkdir(exist_ok=True)
    (ROOT/'custom_nodes').mkdir(exist_ok=True)
    config = ROOT/'model-paths.yaml'
    model_root = (INSTALL/'ComfyUI/models').as_posix()
    config.write_text('installed_models:\n  base_path: "'+model_root+'"\n'+''.join('  '+kind+': '+kind+'\n' for kind in ('checkpoints','diffusion_models','text_encoders','clip','vae','loras','latent_upscale_models','upscale_models'))+'  custom_nodes: ../custom_nodes\n', encoding='utf-8')
    command = [str(python), '-B', '-s', str(entry), '--base-directory', str(ROOT), '--extra-model-paths-config', str(config), '--listen', '127.0.0.1', '--port', '8204', '--enable-dynamic-vram', '--bf16-vae', '--cache-none', '--disable-all-custom-nodes', '--disable-api-nodes', '--preview-method', 'none', '--disable-auto-launch']
    if args.mode == 'image':
        command += ['--whitelist-custom-nodes', 'krea-2-svdquant']
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1')
    log = ROOT/'renderer.log'
    with log.open('ab') as stream:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    state = {'pid': process.pid, 'port': 8204, 'log': str(log), 'command': command, 'offline': True, 'mode': args.mode}
    (ROOT/'service.json').write_text(json.dumps(state, indent=2), encoding='utf-8')
    print(json.dumps(state, indent=2))


if __name__ == '__main__':
    main()
