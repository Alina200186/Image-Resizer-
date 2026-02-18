import subprocess
import os
from pathlib import Path

# Target dimensions (width, height)
target_width = 886
target_height = 1920

# Input folder (current directory)
input_folder = '.'
# Output folder for resized videos
output_folder = 'resized_videos'
os.makedirs(output_folder, exist_ok=True)

# Video files to process
video_files = [
    '6940b6594b2141e8a7a39f676d4f0f4c.mov',
    'RPReplay_Final1768464861.mov',
    'RPReplay_Final1768465403.mov'
]

print(f"Resizing videos to {target_width} × {target_height}px")
print(f"Output folder: {output_folder}\n")

# Process each video
for video_file in video_files:
    input_path = os.path.join(input_folder, video_file)
    
    if not os.path.exists(input_path):
        print(f"⚠️  Warning: {input_path} not found, skipping...")
        continue
    
    print(f"Processing: {video_file}")
    
    # Get base filename and create output path
    base_name = Path(video_file).stem
    output_filename = f"{base_name}_{target_width}x{target_height}.mov"
    output_path = os.path.join(output_folder, output_filename)
    
    # Use ffmpeg to resize the video
    # -vf scale: Resize video to target dimensions
    # -c:v copy: Copy video codec (faster, but may not work with all formats)
    # If copy doesn't work, we'll use libx264
    
    ffmpeg_cmd = [
        'ffmpeg',
        '-i', input_path,
        '-vf', f'scale={target_width}:{target_height}:force_original_aspect_ratio=decrease,pad={target_width}:{target_height}:(ow-iw)/2:(oh-ih)/2',
        '-c:v', 'libx264',
        '-preset', 'medium',
        '-crf', '23',
        '-pix_fmt', 'yuv420p',
        '-c:a', 'copy',  # Copy audio for now, will be re-encoded in H.264 conversion
        '-y',  # Overwrite output file if it exists
        output_path
    ]
    
    try:
        print(f"  Resizing to {target_width} × {target_height}px...")
        result = subprocess.run(
            ffmpeg_cmd,
            capture_output=True,
            text=True,
            check=True
        )
        print(f"  ✅ Saved: {output_filename}")
        
        # Verify the dimensions
        verify_cmd = [
            'ffprobe',
            '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height',
            '-of', 'default=noprint_wrappers=1',
            output_path
        ]
        verify_result = subprocess.run(verify_cmd, capture_output=True, text=True)
        if verify_result.returncode == 0:
            print(f"  Verification: {verify_result.stdout.strip()}")
        
    except subprocess.CalledProcessError as e:
        print(f"  ⚠️  Error resizing {video_file}: {e.stderr}")
    
    print()

print(f"\n✅ All videos resized!")
print(f"📁 Resized videos saved in: {output_folder}/")
