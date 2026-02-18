import cv2
import os
import glob
from pathlib import Path

# Target dimensions (width, height)
dimensions = [
    (1242, 2688),  # Portrait
    (2688, 1242),  # Landscape
    (1284, 2778),  # Portrait
    (2778, 1284),  # Landscape
]

# Create output folder
output_folder = 'resized_images'
os.makedirs(output_folder, exist_ok=True)

# Find all image files
image_extensions = ['*.png', '*.PNG', '*.jpg', '*.JPG', '*.jpeg', '*.JPEG', 
                    '*.gif', '*.GIF', '*.bmp', '*.BMP', '*.tiff', '*.TIFF', 
                    '*.webp', '*.WEBP']

image_files = []
for ext in image_extensions:
    image_files.extend(glob.glob(ext))

# Remove duplicates and sort
image_files = sorted(list(set(image_files)))

print(f"Found {len(image_files)} image(s) to process")
print(f"Output folder: {output_folder}\n")

# Process each image
for img_path in image_files:
    print(f"Processing: {img_path}")
    
    # Read the image
    img = cv2.imread(img_path)
    
    if img is None:
        print(f"  ⚠️  Warning: Could not read {img_path}, skipping...")
        continue
    
    # Get original dimensions
    original_height, original_width = img.shape[:2]
    print(f"  Original: {original_width} x {original_height}")
    
    # Get base filename without extension
    base_name = Path(img_path).stem
    extension = Path(img_path).suffix
    
    # Resize to each dimension
    for width, height in dimensions:
        # Resize the image
        resized_img = cv2.resize(img, (width, height), interpolation=cv2.INTER_LANCZOS4)
        
        # Create output filename
        output_filename = f"{base_name}_{width}x{height}{extension}"
        output_path = os.path.join(output_folder, output_filename)
        
        # Save the resized image
        cv2.imwrite(output_path, resized_img)
        print(f"  ✓ Saved: {output_filename} ({width} x {height})")
    
    print()

print(f"\n✅ All images processed successfully!")
print(f"📁 Resized images saved in: {output_folder}/")
