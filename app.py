import os
import re
import shutil
import uuid
import zipfile
import threading
from pathlib import Path

import cv2
import subprocess
from flask import (
    Flask, render_template, request, jsonify, send_file, send_from_directory
)

JOB_ID_PATTERN = re.compile(r'^[a-f0-9]{8}$')

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'uploads')
app.config['OUTPUT_FOLDER'] = os.path.join(os.path.dirname(__file__), 'output')
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.webp'}
VIDEO_EXTENSIONS = {'.mov', '.mp4', '.avi', '.mkv', '.m4v'}

APPLE_IMAGE_PRESETS = {
    'iphone_6.5_portrait': {'label': 'iPhone 6.5" Portrait', 'width': 1242, 'height': 2688},
    'iphone_6.5_landscape': {'label': 'iPhone 6.5" Landscape', 'width': 2688, 'height': 1242},
    'iphone_6.7_portrait': {'label': 'iPhone 6.7" Portrait', 'width': 1284, 'height': 2778},
    'iphone_6.7_landscape': {'label': 'iPhone 6.7" Landscape', 'width': 2778, 'height': 1284},
    'iphone_6.9_portrait': {'label': 'iPhone 6.9" Portrait', 'width': 1320, 'height': 2868},
    'iphone_6.9_landscape': {'label': 'iPhone 6.9" Landscape', 'width': 2868, 'height': 1320},
    'ipad_13_portrait': {'label': 'iPad 13" Portrait', 'width': 2048, 'height': 2732},
    'ipad_13_landscape': {'label': 'iPad 13" Landscape', 'width': 2732, 'height': 2048},
}

APPLE_VIDEO_PRESETS = {
    'video_portrait': {'label': 'App Preview Portrait', 'width': 886, 'height': 1920},
    'video_landscape': {'label': 'App Preview Landscape', 'width': 1920, 'height': 886},
}

# In-memory job tracking
jobs = {}


def validate_job_id(job_id):
    """Validate job_id is a safe hex string to prevent path traversal."""
    return bool(job_id and JOB_ID_PATTERN.match(job_id))


def cleanup_job_files(job_id):
    """Remove all uploaded and output files for a job."""
    for base in [app.config['UPLOAD_FOLDER'], app.config['OUTPUT_FOLDER']]:
        job_dir = os.path.join(base, job_id)
        if os.path.isdir(job_dir):
            shutil.rmtree(job_dir, ignore_errors=True)
    zip_path = os.path.join(app.config['OUTPUT_FOLDER'], f'{job_id}.zip')
    if os.path.isfile(zip_path):
        os.remove(zip_path)


def get_file_type(filename):
    ext = Path(filename).suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        return 'image'
    if ext in VIDEO_EXTENSIONS:
        return 'video'
    return None


def process_image(input_path, output_dir, dimensions, job_id, file_index, total_files):
    """Resize an image to the given dimensions."""
    img = cv2.imread(input_path)
    if img is None:
        return []

    base_name = Path(input_path).stem
    extension = Path(input_path).suffix
    results = []

    for i, (key, dim) in enumerate(dimensions.items()):
        w, h = dim['width'], dim['height']
        resized = cv2.resize(img, (w, h), interpolation=cv2.INTER_LANCZOS4)
        out_name = f"{base_name}_{w}x{h}{extension}"
        out_path = os.path.join(output_dir, out_name)
        cv2.imwrite(out_path, resized)
        results.append(out_name)

        # Update progress
        step = file_index * len(dimensions) + i + 1
        total_steps = total_files * len(dimensions)
        jobs[job_id]['progress'] = int((step / total_steps) * 100)
        jobs[job_id]['current_file'] = f"Resizing {base_name} to {w}x{h}"

    return results


def process_video(input_path, output_dir, dimensions, job_id, file_index, total_files):
    """Resize and encode a video to H.264 with Apple-compatible settings."""
    base_name = Path(input_path).stem
    results = []

    for i, (key, dim) in enumerate(dimensions.items()):
        w, h = dim['width'], dim['height']
        out_name = f"{base_name}_{w}x{h}_h264.mov"
        out_path = os.path.join(output_dir, out_name)

        jobs[job_id]['current_file'] = f"Processing {base_name} to {w}x{h}"

        ffmpeg_cmd = [
            'ffmpeg',
            '-i', input_path,
            '-vf', f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2',
            '-c:v', 'libx264',
            '-preset', 'medium',
            '-crf', '23',
            '-r', '30',
            '-pix_fmt', 'yuv420p',
            '-movflags', '+faststart',
            '-c:a', 'aac',
            '-b:a', '256k',
            '-ar', '48000',
            '-ac', '2',
            '-y',
            out_path
        ]

        try:
            subprocess.run(ffmpeg_cmd, capture_output=True, text=True, check=True)
            results.append(out_name)
        except subprocess.CalledProcessError as e:
            jobs[job_id].setdefault('errors', []).append(
                f"Failed to process {base_name}: {e.stderr[:200] if e.stderr else 'Unknown error'}"
            )

        step = file_index * len(dimensions) + i + 1
        total_steps = total_files * len(dimensions)
        jobs[job_id]['progress'] = int((step / total_steps) * 100)

    return results


def run_processing(job_id):
    """Background worker that processes all files for a job."""
    job = jobs[job_id]
    job['status'] = 'processing'
    job['progress'] = 0

    output_dir = os.path.join(app.config['OUTPUT_FOLDER'], job_id)
    os.makedirs(output_dir, exist_ok=True)

    files = job['files']
    image_dims = {k: v for k, v in APPLE_IMAGE_PRESETS.items() if k in job['image_presets']}
    video_dims = {k: v for k, v in APPLE_VIDEO_PRESETS.items() if k in job['video_presets']}

    all_results = []
    total_files = len(files)

    for idx, file_info in enumerate(files):
        fpath = file_info['path']
        ftype = file_info['type']

        if ftype == 'image' and image_dims:
            results = process_image(fpath, output_dir, image_dims, job_id, idx, total_files)
            all_results.extend(results)
        elif ftype == 'video' and video_dims:
            results = process_video(fpath, output_dir, video_dims, job_id, idx, total_files)
            all_results.extend(results)

    job['results'] = all_results
    job['progress'] = 100
    job['status'] = 'done'
    job['current_file'] = ''


@app.route('/')
def index():
    return render_template(
        'index.html',
        image_presets=APPLE_IMAGE_PRESETS,
        video_presets=APPLE_VIDEO_PRESETS,
    )


@app.route('/upload', methods=['POST'])
def upload():
    if 'files' not in request.files:
        return jsonify({'error': 'No files provided'}), 400

    uploaded = request.files.getlist('files')
    job_id = str(uuid.uuid4())[:8]
    job_upload_dir = os.path.join(app.config['UPLOAD_FOLDER'], job_id)
    os.makedirs(job_upload_dir, exist_ok=True)

    file_infos = []
    for f in uploaded:
        if not f.filename:
            continue
        ftype = get_file_type(f.filename)
        if ftype is None:
            continue
        safe_name = f"{uuid.uuid4().hex[:6]}_{Path(f.filename).name}"
        save_path = os.path.join(job_upload_dir, safe_name)
        f.save(save_path)
        file_infos.append({
            'original_name': f.filename,
            'path': save_path,
            'type': ftype,
        })

    if not file_infos:
        return jsonify({'error': 'No valid image or video files found'}), 400

    has_images = any(fi['type'] == 'image' for fi in file_infos)
    has_videos = any(fi['type'] == 'video' for fi in file_infos)

    return jsonify({
        'job_id': job_id,
        'files': [{'name': fi['original_name'], 'type': fi['type']} for fi in file_infos],
        'has_images': has_images,
        'has_videos': has_videos,
    })


@app.route('/process', methods=['POST'])
def process():
    data = request.get_json()
    job_id = data.get('job_id')
    image_presets = data.get('image_presets', [])
    video_presets = data.get('video_presets', [])

    if not validate_job_id(job_id):
        return jsonify({'error': 'Invalid job_id'}), 400

    # Reconstruct file list from upload dir
    job_upload_dir = os.path.join(app.config['UPLOAD_FOLDER'], job_id)
    if not os.path.isdir(job_upload_dir):
        return jsonify({'error': 'Job not found'}), 404

    file_infos = []
    for fname in os.listdir(job_upload_dir):
        fpath = os.path.join(job_upload_dir, fname)
        ftype = get_file_type(fname)
        if ftype:
            file_infos.append({'path': fpath, 'type': ftype})

    if not file_infos:
        return jsonify({'error': 'No files to process'}), 400

    if not image_presets and not video_presets:
        return jsonify({'error': 'No dimensions selected'}), 400

    jobs[job_id] = {
        'status': 'queued',
        'progress': 0,
        'current_file': '',
        'files': file_infos,
        'image_presets': image_presets,
        'video_presets': video_presets,
        'results': [],
    }

    thread = threading.Thread(target=run_processing, args=(job_id,))
    thread.daemon = True
    thread.start()

    return jsonify({'status': 'started', 'job_id': job_id})


@app.route('/progress/<job_id>')
def progress(job_id):
    if not validate_job_id(job_id):
        return jsonify({'error': 'Invalid job_id'}), 400
    job = jobs.get(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    return jsonify({
        'status': job['status'],
        'progress': job['progress'],
        'current_file': job['current_file'],
        'results': job.get('results', []),
        'errors': job.get('errors', []),
    })


@app.route('/download/<job_id>/<filename>')
def download_file(job_id, filename):
    if not validate_job_id(job_id):
        return jsonify({'error': 'Invalid job_id'}), 400
    output_dir = os.path.join(app.config['OUTPUT_FOLDER'], job_id)
    safe_filename = Path(filename).name  # prevent path traversal
    return send_from_directory(output_dir, safe_filename, as_attachment=True)


@app.route('/download-all/<job_id>')
def download_all(job_id):
    if not validate_job_id(job_id):
        return jsonify({'error': 'Invalid job_id'}), 400
    output_dir = os.path.join(app.config['OUTPUT_FOLDER'], job_id)
    if not os.path.isdir(output_dir):
        return jsonify({'error': 'Job not found'}), 404

    zip_path = os.path.join(app.config['OUTPUT_FOLDER'], f'{job_id}.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for fname in os.listdir(output_dir):
            fpath = os.path.join(output_dir, fname)
            if os.path.isfile(fpath):
                zf.write(fpath, fname)

    return send_file(zip_path, as_attachment=True, download_name='apple_formatted_media.zip')


@app.route('/cleanup/<job_id>', methods=['POST'])
def cleanup(job_id):
    if not validate_job_id(job_id):
        return jsonify({'error': 'Invalid job_id'}), 400
    cleanup_job_files(job_id)
    jobs.pop(job_id, None)
    return jsonify({'status': 'cleaned'})


if __name__ == '__main__':
    app.run(debug=True, port=5001)
