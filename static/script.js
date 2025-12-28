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

    form.addEventListener('submit', function (e) {
        e.preventDefault();

        // Reset UI
        resetSteps();
        progressFill.style.width = '0%';
        progressPercentage.textContent = '0%';
        progressStatus.textContent = 'Ready to start';
        progressContainer.style.display = 'block';
        resultsDiv.style.display = 'none';
        downloadLink.style.display = 'none';
        errorMessageDiv.style.display = 'none';

        const formData = new FormData(form);
        const videoFile = formData.get('video');
        const language = formData.get('language');

        console.log('Processing video:', videoFile.name, 'in language:', language);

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

                    // Complete all steps
                    [stepExtract, stepConvert, stepTranscribe, stepTranslate].forEach(step => {
                        completeStep(step);
                    });

                    // Hide progress and show results
                    setTimeout(() => {
                        progressContainer.style.display = 'none';
                        resultsDiv.style.display = 'block';
                        messageP.textContent = 'Processing complete!';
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
                    eventSource.close();
                    break;
            }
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