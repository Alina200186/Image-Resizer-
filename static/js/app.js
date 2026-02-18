document.addEventListener('alpine:init', () => {
    Alpine.data('appState', () => ({
        // State
        step: 'upload',       // upload | configure | processing | done
        files: [],
        dragOver: false,
        jobId: null,
        hasImages: false,
        hasVideos: false,
        selectedImagePresets: [],
        selectedVideoPresets: [],
        progress: 0,
        currentFile: '',
        results: [],
        processingErrors: [],
        uploading: false,
        errorMessage: '',

        // File handling
        handleDrop(e) {
            this.dragOver = false;
            const dt = e.dataTransfer;
            if (dt.files.length) {
                this.addFiles(dt.files);
            }
        },

        handleFileInput(e) {
            if (e.target.files.length) {
                this.addFiles(e.target.files);
            }
        },

        addFiles(fileList) {
            for (const f of fileList) {
                const ext = f.name.split('.').pop().toLowerCase();
                const imageExts = ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'tiff', 'webp'];
                const videoExts = ['mov', 'mp4', 'avi', 'mkv', 'm4v'];
                if (imageExts.includes(ext) || videoExts.includes(ext)) {
                    this.files.push(f);
                }
            }
            this.errorMessage = '';
        },

        removeFile(index) {
            this.files.splice(index, 1);
        },

        formatSize(bytes) {
            if (bytes < 1024) return bytes + ' B';
            if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
            return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
        },

        fileIcon(name) {
            const ext = name.split('.').pop().toLowerCase();
            const videoExts = ['mov', 'mp4', 'avi', 'mkv', 'm4v'];
            return videoExts.includes(ext) ? 'video' : 'image';
        },

        // Upload
        async uploadFiles() {
            if (!this.files.length) {
                this.errorMessage = 'Please add at least one file.';
                return;
            }
            this.uploading = true;
            this.errorMessage = '';

            const formData = new FormData();
            for (const f of this.files) {
                formData.append('files', f);
            }

            try {
                const res = await fetch('/upload', { method: 'POST', body: formData });
                const data = await res.json();
                if (!res.ok) {
                    this.errorMessage = data.error || 'Upload failed';
                    this.uploading = false;
                    return;
                }
                this.jobId = data.job_id;
                this.hasImages = data.has_images;
                this.hasVideos = data.has_videos;
                this.step = 'configure';
            } catch (err) {
                this.errorMessage = 'Upload failed. Please try again.';
            }
            this.uploading = false;
        },

        // Processing
        togglePreset(preset, type) {
            const list = type === 'image' ? this.selectedImagePresets : this.selectedVideoPresets;
            const idx = list.indexOf(preset);
            if (idx === -1) {
                list.push(preset);
            } else {
                list.splice(idx, 1);
            }
        },

        isSelected(preset, type) {
            const list = type === 'image' ? this.selectedImagePresets : this.selectedVideoPresets;
            return list.includes(preset);
        },

        selectAllImages() {
            const keys = Object.keys(window.IMAGE_PRESETS);
            if (this.selectedImagePresets.length === keys.length) {
                this.selectedImagePresets = [];
            } else {
                this.selectedImagePresets = [...keys];
            }
        },

        selectAllVideos() {
            const keys = Object.keys(window.VIDEO_PRESETS);
            if (this.selectedVideoPresets.length === keys.length) {
                this.selectedVideoPresets = [];
            } else {
                this.selectedVideoPresets = [...keys];
            }
        },

        async startProcessing() {
            if (!this.selectedImagePresets.length && !this.selectedVideoPresets.length) {
                this.errorMessage = 'Please select at least one dimension.';
                return;
            }
            this.errorMessage = '';
            this.step = 'processing';
            this.progress = 0;

            try {
                const res = await fetch('/process', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        job_id: this.jobId,
                        image_presets: this.selectedImagePresets,
                        video_presets: this.selectedVideoPresets,
                    }),
                });
                const data = await res.json();
                if (!res.ok) {
                    this.errorMessage = data.error || 'Processing failed';
                    this.step = 'configure';
                    return;
                }
                this.pollProgress();
            } catch (err) {
                this.errorMessage = 'Failed to start processing.';
                this.step = 'configure';
            }
        },

        async pollProgress() {
            const poll = async () => {
                try {
                    const res = await fetch(`/progress/${this.jobId}`);
                    const data = await res.json();
                    this.progress = data.progress;
                    this.currentFile = data.current_file;

                    if (data.status === 'done') {
                        this.results = data.results;
                        this.processingErrors = data.errors || [];
                        this.step = 'done';
                        return;
                    }
                } catch (err) {
                    // retry
                }
                setTimeout(poll, 500);
            };
            poll();
        },

        // Reset
        async startOver() {
            if (this.jobId) {
                fetch(`/cleanup/${this.jobId}`, { method: 'POST' }).catch(() => {});
            }
            this.step = 'upload';
            this.files = [];
            this.jobId = null;
            this.hasImages = false;
            this.hasVideos = false;
            this.selectedImagePresets = [];
            this.selectedVideoPresets = [];
            this.progress = 0;
            this.currentFile = '';
            this.results = [];
            this.processingErrors = [];
            this.errorMessage = '';
        },
    }));
});
