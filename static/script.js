// static/script.js
document.addEventListener('DOMContentLoaded', function () {
    const form = document.getElementById('upload-form');
    const progressContainer = document.querySelector('.progress-container');
    const progressFill = document.getElementById('progress-fill');
    const progressPercentage = document.getElementById('progress-percentage');
    const progressStatus = document.getElementById('progress-status');
    const resultsDiv = document.getElementById('results');
    const messageP = document.getElementById('message');
    const downloadLink = document.getElementById('download-link');
    const errorMessageDiv = document.getElementById('error-message');

    // Progress step elements
    const stepExtract = document.getElementById('step-extract');
    const stepConvert = document.getElementById('step-convert');
    const stepTranscribe = document.getElementById('step-transcribe');
    const stepTranslate = document.getElementById('step-translate');

    // Reset all steps
    function resetSteps() {
        [stepExtract, stepConvert, stepTranscribe, stepTranslate].forEach(step => {
            step.classList.remove('active', 'completed');
        });
    }

    // Mark step as active
    function setActiveStep(step) {
        step.classList.add('active');
        step.classList.remove('completed');
    }

    // Mark step as completed
    function completeStep(step) {
        step.classList.add('completed');
        step.classList.remove('active');
    }

    // Mode toggle logic
    window.toggleMode = function () {
        const mode = document.querySelector('input[name="mode"]:checked').value;
        const groupFile = document.getElementById('group-file');
        const groupFolder = document.getElementById('group-folder');
        const fileInput = document.getElementById('video');
        const folderInput = document.getElementById('folderPath');

        if (mode === 'single') {
            groupFile.style.display = 'block';
            groupFolder.style.display = 'none';
            fileInput.required = true;
            folderInput.required = false;
            folderInput.value = ''; // Clear folder path
        } else {
            groupFile.style.display = 'none';
            groupFolder.style.display = 'block';
            fileInput.required = false;
            fileInput.value = ''; // Clear file selection
            folderInput.required = true;
        }
    }

    // Browse folder function
    window.browseFolder = function () {
        const btn = document.querySelector('button[onclick="browseFolder()"]');
        const originalText = btn.textContent;
        btn.textContent = 'Opening...';

        fetch('/browse')
            .then(response => response.json())
            .then(data => {
                if (data.path) {
                    document.getElementById('folderPath').value = data.path;
                    // Show scan button when folder is selected
                    document.getElementById('scan-btn').style.display = 'inline-block';
                }
            })
            .catch(err => console.error('Error browsing:', err))
            .finally(() => {
                btn.textContent = originalText;
            });
    }

    // Scan folder function
    window.scanFolder = function () {
        const folderPath = document.getElementById('folderPath').value;
        if (!folderPath) {
            alert('Please select a folder first');
            return;
        }

        const scanBtn = document.getElementById('scan-btn');
        scanBtn.textContent = 'Scanning...';
        scanBtn.disabled = true;

        const formData = new FormData();
        formData.append('folderPath', folderPath);

        fetch('/scan', {
            method: 'POST',
            body: formData
        })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    displayFileList(data.files, data.total);
                } else {
                    alert('Error scanning folder: ' + (data.error || 'Unknown error'));
                }
            })
            .catch(error => {
                console.error('Error scanning:', error);
                alert('Error scanning folder: ' + error);
            })
            .finally(() => {
                scanBtn.textContent = '🔍 Scan';
                scanBtn.disabled = false;
            });
    }

    // Display file list
    function displayFileList(files, total) {
        const fileList = document.getElementById('file-list');
        const fileCount = document.getElementById('file-count');
        const container = document.getElementById('file-list-container');

        fileCount.textContent = total;

        // Build file list HTML
        let html = '<table style="width: 100%; border-collapse: collapse;">';
        html += '<thead><tr style="background: #f0f0f0;"><th style="padding: 8px; text-align: left;">File</th><th style="padding: 8px; text-align: right;">Size</th><th style="padding: 8px; text-align: center;">Status</th></tr></thead>';
        html += '<tbody>';

        files.forEach((file, index) => {
            const statusBadge = file.processed
                ? '<span style="background: #28a745; color: white; padding: 2px 8px; border-radius: 3px; font-size: 11px;">✓ Done</span>'
                : '<span style="background: #6c757d; color: white; padding: 2px 8px; border-radius: 3px; font-size: 11px;">Pending</span>';

            html += `<tr style="border-bottom: 1px solid #ddd;" id="file-row-${index}">`;
            html += `<td style="padding: 8px; color: #000;">${file.name}</td>`;
            html += `<td style="padding: 8px; text-align: right; color: #000;">${file.size_mb} MB</td>`;
            html += `<td style="padding: 8px; text-align: center;" id="file-status-${index}">${statusBadge}</td>`;
            html += '</tr>';
        });

        html += '</tbody></table>';
        container.innerHTML = html;
        fileList.style.display = 'block';
    }

    // Stop batch processing
    window.stopBatch = function () {
        if (!confirm('Are you sure you want to stop batch processing?')) {
            return;
        }

        fetch('/stop', {
            method: 'POST'
        })
            .then(response => response.json())
            .then(data => {
                console.log('Stop signal sent:', data);
            })
            .catch(error => {
                console.error('Error stopping batch:', error);
            });
    }

    form.addEventListener('submit', function (e) {
        e.preventDefault();

        // Reset UI
        resetSteps();
        progressFill.style.width = '0%';
        progressPercentage.textContent = '0%';
        progressStatus.textContent = 'Starting...';
        progressContainer.style.display = 'block';
        resultsDiv.style.display = 'none';
        downloadLink.style.display = 'none';
        errorMessageDiv.style.display = 'none';

        const formData = new FormData(form);

        // Remove empty fields based on mode to keep request clean
        const mode = document.querySelector('input[name="mode"]:checked').value;
        if (mode === 'single') {
            formData.delete('folderPath');
        } else {
            formData.delete('video');
        }

        console.log('Processing mode:', mode);

        // Connect to SSE for real progress updates
        connectToProgressStream(formData);

        // Start the actual processing
        startProcessing(formData);
    });

    function connectToProgressStream(formData) {
        const eventSource = new EventSource('/progress');

        eventSource.onopen = function () {
            console.log('Connected to progress stream');
            progressStatus.textContent = 'Connected to server...';
        };

        eventSource.onmessage = function (event) {
            const data = JSON.parse(event.data);
            console.log('Progress update:', data);

            switch (data.type) {
                case 'start':
                    progressStatus.textContent = data.message;
                    progressFill.style.width = '0%';
                    progressPercentage.textContent = '0%';
                    progressContainer.style.display = 'block';
                    // Show stop button for batch mode
                    const mode = document.querySelector('input[name="mode"]:checked').value;
                    if (mode === 'batch') {
                        document.getElementById('stop-btn').style.display = 'inline-block';
                        document.getElementById('process-btn').disabled = true;
                    }
                    break;

                case 'file_start':
                    // Update status to show current file
                    if (data.payload) {
                        progressStatus.textContent = `[${data.payload.index}/${data.payload.total}] Processing: ${data.payload.file} (${data.payload.size_mb} MB)`;
                        progressFill.style.width = data.progress + '%';
                        progressPercentage.textContent = data.progress + '%';
                        // Highlight current file in list
                        updateFileStatus(data.payload.index - 1, 'processing');
                    }
                    break;

                case 'file_complete':
                    // Mark file as complete (green)
                    if (data.payload) {
                        updateFileStatus(data.payload.index - 1, 'complete');
                        progressFill.style.width = data.progress + '%';
                        progressFill.style.background = '#28a745'; // Green
                        progressPercentage.textContent = data.progress + '%';
                        // Reset to normal color after a moment
                        setTimeout(() => {
                            progressFill.style.background = '';
                        }, 1000);
                    }
                    break;

                case 'file_failed':
                    // Mark file as failed
                    if (data.payload) {
                        updateFileStatus(data.payload.index - 1, 'failed');
                    }
                    break;

                case 'file_skipped':
                    // File was skipped (already processed)
                    if (data.payload) {
                        updateFileStatus(data.payload.index - 1, 'skipped');
                    }
                    break;

                case 'progress':
                    progressFill.style.width = data.progress + '%';
                    progressPercentage.textContent = data.progress + '%';
                    progressStatus.textContent = data.message;

                    // Update step indicators based on progress
                    if (data.progress < 30) {
                        setActiveStep(stepExtract);
                    } else if (data.progress < 60) {
                        setActiveStep(stepConvert);
                    } else if (data.progress < 90) {
                        setActiveStep(stepTranscribe);
                    } else {
                        setActiveStep(stepTranslate);
                    }
                    break;

                case 'completed':
                    progressFill.style.width = '100%';
                    progressPercentage.textContent = '100%';
                    progressStatus.textContent = data.message;

                    // Hide stop button, enable process button
                    document.getElementById('stop-btn').style.display = 'none';
                    document.getElementById('process-btn').disabled = false;

                    // Complete all steps
                    [stepExtract, stepConvert, stepTranscribe, stepTranslate].forEach(step => {
                        completeStep(step);
                    });

                    // Hide progress and show results
                    setTimeout(() => {
                        progressContainer.style.display = 'none';
                        resultsDiv.style.display = 'block';
                        // Use the message from backend (Process X, Skipped Y)
                        messageP.textContent = data.message || 'Processing complete!';
                        // Set download link from payload
                        if (data.payload && data.payload.download_url) {
                            downloadLink.href = data.payload.download_url;
                            downloadLink.style.display = 'inline-block';
                        }
                    }, 1500);

                    eventSource.close();
                    break;

                case 'error':
                    errorMessageDiv.textContent = data.message;
                    errorMessageDiv.style.display = 'block';
                    progressContainer.style.display = 'none';
                    // Hide stop button, enable process button
                    document.getElementById('stop-btn').style.display = 'none';
                    document.getElementById('process-btn').disabled = false;
                    eventSource.close();
                    break;
            }
        };

        // Helper function to update file status in the list
        function updateFileStatus(index, status) {
            const statusCell = document.getElementById(`file-status-${index}`);
            if (!statusCell) return;

            let badge = '';
            switch (status) {
                case 'processing':
                    badge = '<span style="background: #007bff; color: white; padding: 2px 8px; border-radius: 3px; font-size: 11px;">⏳ Processing...</span>';
                    break;
                case 'complete':
                    badge = '<span style="background: #28a745; color: white; padding: 2px 8px; border-radius: 3px; font-size: 11px;">✓ Done</span>';
                    break;
                case 'failed':
                    badge = '<span style="background: #dc3545; color: white; padding: 2px 8px; border-radius: 3px; font-size: 11px;">✗ Failed</span>';
                    break;
                case 'skipped':
                    badge = '<span style="background: #ffc107; color: black; padding: 2px 8px; border-radius: 3px; font-size: 11px;">⊘ Skipped</span>';
                    break;
            }
            statusCell.innerHTML = badge;
        };

        eventSource.onerror = function (event) {
            console.error('SSE Error:', event);
            progressStatus.textContent = 'Connection lost. Please try again.';
            eventSource.close();
        };
    }

    // Legacy simulation function (kept for backup)
    function simulateProcessing(videoName, language) {
        let progress = 0;
        let stepIndex = 0;
        const steps = [
            { step: stepExtract, name: 'Analyzing video duration', progress: 10 },
            { step: stepExtract, name: 'Extracting audio', progress: 25 },
            { step: stepConvert, name: 'Preparing chunks', progress: 35 },
            { step: stepTranscribe, name: 'Transcribing chunks', progress: 70 },
            { step: stepTranslate, name: 'Translating segments', progress: 90 },
            { step: stepTranslate, name: 'Combining results', progress: 95 },
            { step: stepTranslate, name: 'Complete!', progress: 100 }
        ];

        // Mark initial step as active
        if (steps.length > 0) {
            setActiveStep(steps[0].step);
        }

        const interval = setInterval(() => {
            if (stepIndex < steps.length) {
                const step = steps[stepIndex];

                // Update progress
                progressFill.style.width = step.progress + '%';
                progressPercentage.textContent = step.progress + '%';
                progressStatus.textContent = step.name;

                // Mark step as completed and next as active
                if (stepIndex > 0) {
                    completeStep(steps[stepIndex - 1].step);
                }

                // Move to next step
                stepIndex++;
            } else {
                // Processing simulation complete
                clearInterval(interval);

                // Hide progress bar and show results
                progressContainer.style.display = 'none';
                resultsDiv.style.display = 'block';
                messageP.textContent = 'Processing complete!';
                downloadLink.style.display = 'inline-block';
                progressStatus.textContent = 'Complete!';

                // Make actual API call to process the video
                processVideo(formData);
            }
        }, 1500); // 1.5 seconds between steps
    }

    function startProcessing(formData) {
        fetch('/process', {
            method: 'POST',
            body: formData
        })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    console.log('Processing started successfully');
                } else {
                    errorMessageDiv.textContent = data.error || 'An unknown error occurred.';
                    errorMessageDiv.style.display = 'block';
                }
            })
            .catch(error => {
                errorMessageDiv.textContent = 'An error occurred: ' + error;
                errorMessageDiv.style.display = 'block';
                console.error('Error:', error);
            });
    }

    // Simulate progress updates for demonstration
    // In a real implementation, you would use Server-Sent Events (SSE)
    // or WebSocket for real-time progress updates
    function simulateProgress() {
        let progress = 0;
        const steps = [
            { step: stepExtract, name: 'Extracting Audio', progress: 25 },
            { step: stepConvert, name: 'Converting Audio', progress: 50 },
            { step: stepTranscribe, name: 'Transcribing', progress: 75 },
            { step: stepTranslate, name: 'Translating', progress: 100 }
        ];

        steps.forEach((stepInfo, index) => {
            setTimeout(() => {
                setActiveStep(stepInfo.step);
                progressStatus.textContent = stepInfo.name;
                progressFill.style.width = stepInfo.progress + '%';
                progressPercentage.textContent = stepInfo.progress + '%';

                setTimeout(() => {
                    completeStep(stepInfo.step);
                }, 500);
            }, index * 2000); // 2 seconds between steps
        });
    }

    // Uncomment the line below to enable progress simulation
    // form.addEventListener('submit', simulateProgress);
});