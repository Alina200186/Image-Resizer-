import subprocess
import os
from pathlib import Path

# Target dimensions (width, height)
target_width = 886
target_height = 1920

# Input folder (existing resized videos)
input_folder = 'resized_videos'
# Output folder for H.264 encoded videos
output_folder = 'resized_videos_h264'
os.makedirs(output_folder, exist_ok=True)

# Video files to process
video_files = [
    '6940b6594b2141e8a7a39f676d4f0f4c_886x1920.mov',
    'RPReplay_Final1768464861_886x1920.mov',
    'RPReplay_Final1768465403_886x1920.mov'
]

print(f"Converting videos to H.264 codec")
print(f"Target dimensions: {target_width} x {target_height}px")
print(f"Frame rate: 30 fps")
print(f"Audio: 256kbps AAC, 48kHz, 2-channel stereo (L/R)")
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
    output_filename = f"{base_name}_h264.mov"
    output_path = os.path.join(output_folder, output_filename)
    
    # Use ffmpeg to re-encode to H.264
    # -c:v libx264: Use H.264 video codec
    # -preset medium: Balance between speed and compression
    # -crf 23: High quality (lower = better quality, 18-28 is typical range)
    # -pix_fmt yuv420p: Ensures compatibility
    # -r 30: Set frame rate to 30 fps
    # Audio settings:
    # -c:a aac: Use AAC audio codec
    # -b:a 256k: Audio bitrate 256kbps (stereo)
    # -ar 48000: Sample rate 48kHz
    # -ac 2: 2-channel stereo (1st channel L, 2nd channel R)
    
    ffmpeg_cmd = [
        'ffmpeg',
        '-i', input_path,
        '-c:v', 'libx264',
        '-preset', 'medium',
        '-crf', '23',
        '-r', '30',  # Frame rate 30 fps
        '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart',  # Optimize for streaming
        '-c:a', 'aac',  # Use AAC audio codec
        '-b:a', '256k',  # Audio bitrate 256kbps
        '-ar', '48000',  # Sample rate 48kHz
        '-ac', '2',  # 2-channel stereo (L and R)
        '-y',  # Overwrite output file if it exists
        output_path
    ]
    
    try:
        print(f"  Encoding to H.264...")
        result = subprocess.run(
            ffmpeg_cmd,
            capture_output=True,
            text=True,
            check=True
        )
        print(f"  ✅ Saved: {output_filename}")
        
        # Verify the codec and frame rate
        verify_cmd = [
            'ffprobe',
            '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'stream=codec_name,width,height,r_frame_rate',
            '-of', 'default=noprint_wrappers=1',
            output_path
        ]
        verify_result = subprocess.run(verify_cmd, capture_output=True, text=True)
        if verify_result.returncode == 0:
            print(f"  Verification: {verify_result.stdout.strip()}")
        
    except subprocess.CalledProcessError as e:
        print(f"  ⚠️  Error encoding {video_file}: {e.stderr}")
    
    print()

print(f"\n✅ All videos converted to H.264!")
print(f"📁 H.264 encoded videos saved in: {output_folder}/")
