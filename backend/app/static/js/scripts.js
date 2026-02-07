window.currentReportId = window.currentReportId || null;
window.submitFeedback = async function () {
    const plantInput = document.getElementById('feedbackPlant');
    const diseaseInput = document.getElementById('feedbackDisease');
    if (!plantInput || !diseaseInput) {
        console.error('Feedback inputs not found: feedbackPlant/feedbackDisease');
        return;
    }
    const plantName = plantInput.value.trim();
    const diseaseName = diseaseInput.value.trim();
    if (!plantName || !diseaseName) {
        alert("Vui lòng nhập đầy đủ tên cây và tên bệnh!");
        return;
    }
    if (!window.currentReportId) {
        alert("Không tìm thấy thông tin lượt khám để báo cáo!");
        return;
    }

    const btn = document.getElementById('btn-submit-modal-feedback');
    if (!btn) return;
    const originalText = btn.innerText;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i> Đang gửi...';
    btn.disabled = true;

    try {
        const response = await fetch(`/api/report/correct/${window.currentReportId}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
                // Authorization header is usually handled by cookies or implicit in same-origin
                // but let's assume standard behavior.
            },
            body: JSON.stringify({
                plant_name: plantName,
                disease_name: diseaseName
            })
        });
        const data = await response.json();
        if (data.success) {
            alert(data.message);
            const modalEl = document.getElementById('feedbackModal');
            if (typeof bootstrap !== 'undefined' && modalEl) {
                const modal = bootstrap.Modal.getInstance(modalEl);
                if (modal) modal.hide();
            }
            // Reload page or history if needed
            location.reload();
        } else {
            alert("Lỗi: " + (data.detail || "Không rõ"));
        }
    } catch (error) {
        console.error('Error:', error);
        alert('Lỗi kết nối đến server');
    } finally {
        btn.innerText = originalText;
        btn.disabled = false;
    }
};
document.addEventListener('DOMContentLoaded', () => {
    console.log('Leaf-Check AI Script Loaded');
    const vungTha = document.getElementById('drop-area');
    const inputFile = document.getElementById('fileElem');
    const vungXemTruoc = document.getElementById('preview-container');
    const anhXemTruoc = document.getElementById('preview-image');
    const nhanTaiLen = document.querySelector('.upload-label');
    const nutPhanTich = document.getElementById('btn-predict');
    const phanKetQua = document.getElementById('result-section');
    const dangTai = document.getElementById('loading');
    const noiDungKetQua = document.getElementById('result-content');
    const contributeForm = document.getElementById('contributeForm');
    const nutDongGop = contributeForm ? contributeForm.querySelector('button[type="submit"]') : null;
    const choiceModal = document.getElementById('choice-modal');
    const cameraContainer = document.getElementById('camera-container');
    const videoPreview = document.getElementById('video-preview');
    const cameraCanvas = document.getElementById('camera-canvas');
    const btnCameraChoice = document.getElementById('btn-camera-choice');
    const btnUploadChoice = document.getElementById('btn-upload-choice');
    const btnCancelChoice = document.getElementById('btn-cancel-choice');
    const btnCapture = document.getElementById('btn-capture');
    const btnCancelCamera = document.getElementById('btn-cancel-camera');
    const btnRemoveImage = document.getElementById('btn-remove-image');
    const btnSubmitModal = document.getElementById('btn-submit-modal-feedback');
    if (btnSubmitModal) {
        btnSubmitModal.addEventListener('click', (e) => {
            e.stopPropagation();
            window.submitFeedback();
        });
    }
    let mediaStream = null;
    let selectedFile = null;
    if (vungTha) {
        console.log('Drop area found, attaching click listener');
        vungTha.addEventListener('click', (e) => {
            console.log('Drop area clicked');
            showChoiceModal();
        });
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(tenSuKien => {
            vungTha.addEventListener(tenSuKien, nganChanMacDinh, false);
            document.body.addEventListener(tenSuKien, nganChanMacDinh, false);
        });
        ['dragenter', 'dragover'].forEach(tenSuKien => {
            vungTha.addEventListener(tenSuKien, lamNoiBat, false);
        });
        ['dragleave', 'drop'].forEach(tenSuKien => {
            vungTha.addEventListener(tenSuKien, boNoiBat, false);
        });
        vungTha.addEventListener('drop', xuLyTha, false);
    }
    if (choiceModal) choiceModal.addEventListener('click', (e) => e.stopPropagation());
    if (cameraContainer) cameraContainer.addEventListener('click', (e) => e.stopPropagation());
    if (vungXemTruoc) vungXemTruoc.addEventListener('click', (e) => e.stopPropagation());
    if (inputFile) {
        inputFile.addEventListener('change', function () {
            handleFiles(this.files);
        });
    }
    if (btnCameraChoice) {
        btnCameraChoice.addEventListener('click', (e) => {
            console.log('Camera choice clicked');
            e.stopPropagation();
            moCamera();
        });
    }
    if (btnUploadChoice) {
        btnUploadChoice.addEventListener('click', (e) => {
            console.log('Upload choice clicked');
            e.stopPropagation();
            if (inputFile) inputFile.click();
        });
    }
    if (btnCancelChoice) {
        btnCancelChoice.addEventListener('click', (e) => {
            e.stopPropagation();
            closeChoiceModal();
        });
    }
    if (btnCapture) {
        btnCapture.addEventListener('click', (e) => {
            e.stopPropagation();
            chupAnh();
        });
    }
    if (btnCancelCamera) {
        btnCancelCamera.addEventListener('click', (e) => {
            e.stopPropagation();
            dungCamera();
        });
    }
    if (btnRemoveImage) {
        btnRemoveImage.addEventListener('click', (e) => {
            e.stopPropagation();
            removeImage(e);
        });
    }
    if (nutPhanTich) {
        nutPhanTich.addEventListener('click', uploadAndPredict);
    }
    if (contributeForm) {
        contributeForm.addEventListener('submit', function (e) {
            e.preventDefault();
            guiDongGop();
        });
        loadCommunityMetadata();
    }
    async function loadCommunityMetadata() {
        try {
            const response = await fetch('/api/community/metadata');
            const data = await response.json();
            const plantList = document.getElementById('plantList');
            const diseaseList = document.getElementById('diseaseList');
            if (plantList && data.plants) {
                plantList.innerHTML = data.plants.map(p => `<option value="${p}">`).join('');
            }
            if (diseaseList && data.diseases) {
                diseaseList.innerHTML = data.diseases.map(d => `<option value="${d}">`).join('');
            }
        } catch (error) {
            console.error('Error loading metadata:', error);
        }
    }
    function nganChanMacDinh(e) {
        e.preventDefault();
        e.stopPropagation();
    }
    function lamNoiBat(e) {
        if (vungTha) vungTha.classList.add('highlight');
    }
    function boNoiBat(e) {
        if (vungTha) vungTha.classList.remove('highlight');
    }
    function xuLyTha(e) {
        const dt = e.dataTransfer;
        const files = dt.files;
        handleFiles(files);
    }
    function handleFiles(files) {
        console.log('Handling files:', files);
        if (files && files.length > 0) {
            const file = files[0];
            if (!file.type.startsWith('image/')) {
                alert('Vui lòng chọn file ảnh (JPG, PNG, JPEG)');
                return;
            }
            if (file.size > 10 * 1024 * 1024) {
                alert('File quá lớn. Vui lòng chọn ảnh dưới 10MB.');
                return;
            }
            selectedFile = file;
            xemTruocFile(file);
            if (nutPhanTich) nutPhanTich.disabled = false;
            if (nutDongGop) nutDongGop.disabled = false;
            closeChoiceModal();
        }
    }
    function xemTruocFile(file) {
        const docFile = new FileReader();
        docFile.readAsDataURL(file);
        docFile.onloadend = function () {
            if (anhXemTruoc) {
                anhXemTruoc.src = docFile.result;
                anhXemTruoc.classList.remove('d-none');
            }
            if (vungXemTruoc) vungXemTruoc.classList.remove('hidden', 'd-none');
            if (nhanTaiLen) nhanTaiLen.classList.add('hidden', 'd-none');
        }
    }
    function removeImage(event) {
        if (event) {
            event.preventDefault();
            event.stopPropagation();
        }
        if (inputFile) inputFile.value = '';
        selectedFile = null;
        if (anhXemTruoc) {
            anhXemTruoc.src = '';
            anhXemTruoc.classList.add('d-none');
        }
        if (vungXemTruoc) vungXemTruoc.classList.add('hidden', 'd-none');
        if (nhanTaiLen) nhanTaiLen.classList.remove('hidden', 'd-none');
        if (nutPhanTich) nutPhanTich.disabled = true;
        if (phanKetQua) phanKetQua.classList.add('hidden');
        if (noiDungKetQua) noiDungKetQua.classList.add('hidden');
    }
    async function uploadAndPredict() {
        if (!selectedFile) {
            alert("Vui lòng chọn ảnh trước khi phân tích!");
            return;
        }
        const formData = new FormData();
        formData.append('file', selectedFile);
        if (phanKetQua) phanKetQua.classList.remove('hidden');
        if (dangTai) dangTai.classList.remove('hidden');
        if (noiDungKetQua) noiDungKetQua.classList.add('hidden');
        if (nutPhanTich) nutPhanTich.disabled = true;
        try {
            const response = await fetch('/api/predict', {
                method: 'POST',
                body: formData
            });
            const jsonResponse = await response.json();
            if (jsonResponse.success && jsonResponse.data) {
                hienThiKetQua(jsonResponse.data);
            } else {
                hienThiLoi(jsonResponse.error || 'Không xác định');
            }
        } catch (error) {
            console.error('Lỗi:', error);
            hienThiLoi('Có lỗi xảy ra khi kết nối đến server.');
        } finally {
            if (dangTai) dangTai.classList.add('hidden');
            if (nutPhanTich) nutPhanTich.disabled = false;
        }
    }
    async function guiDongGop() {
        if (!selectedFile) {
            alert("Vui lòng chọn ảnh!");
            return;
        }
        const plantName = document.getElementById('feedbackPlant').value.trim();
        const diseaseName = document.getElementById('feedbackDisease').value.trim();
        if (!plantName || !diseaseName) {
            alert("Vui lòng nhập đầy đủ thông tin cây và bệnh!");
            return;
        }
        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('plant_name', plantName);
        formData.append('disease_name', diseaseName);
        const originalText = nutDongGop.innerHTML;
        nutDongGop.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i> Đang tải lên...';
        nutDongGop.disabled = true;
        try {
            const response = await fetch('/api/community/upload', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();
            if (data.success) {
                alert("Đóng góp thành công! Cảm ơn bạn.");
                if (contributeForm) contributeForm.reset();
                removeImage();
            } else {
                alert("Lỗi: " + (data.detail || data.error));
            }
        } catch (error) {
            console.error(error);
            alert("Lỗi kết nối server.");
        } finally {
            nutDongGop.innerHTML = originalText;
            nutDongGop.disabled = false;
        }
    }
    function hienThiLoi(message) {
        alert('Lỗi: ' + message);
        if (phanKetQua) phanKetQua.classList.add('hidden');
    }
    function hienThiKetQua(data) {
        if (noiDungKetQua) noiDungKetQua.classList.remove('hidden');
        const elName = document.getElementById('disease-label');
        const elTreatment = document.getElementById('treatment-info');
        const elConfBar = document.getElementById('confidence-bar');
        const elConfText = document.getElementById('confidence-text');
        const elYoloTime = document.getElementById('yolo-time');
        const elTotalTime = document.getElementById('total-time');
        if (elName) elName.textContent = data.name;
        if (elTreatment) elTreatment.textContent = data.treatment;
        if (elYoloTime) elYoloTime.textContent = data.yolo_time ? data.yolo_time.toFixed(3) : '--';
        if (elTotalTime) elTotalTime.textContent = data.total_time ? data.total_time.toFixed(3) : '--';
        const btnViewReport = document.getElementById('btn-view-report');
        if (btnViewReport && data.report_id) {
            btnViewReport.href = `/api/report/${data.report_id}`;
            btnViewReport.classList.remove('hidden');
            window.currentReportId = data.report_id;
        }
        if (elConfBar && elConfText) {
            const phanTramTinCay = Math.round(data.confidence * 100);
            elConfBar.style.width = '0%';
            elConfText.textContent = '0%';
            setTimeout(() => {
                elConfBar.style.width = phanTramTinCay + '%';
                let hienTai = 0;
                const buoc = phanTramTinCay / 30;
                const khoangThoiGian = setInterval(() => {
                    hienTai += buoc;
                    if (hienTai >= phanTramTinCay) {
                        hienTai = phanTramTinCay;
                        clearInterval(khoangThoiGian);
                    }
                    elConfText.textContent = Math.round(hienTai) + '%';
                }, 30);
            }, 100);
        }
        if (phanKetQua) phanKetQua.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    function showChoiceModal() {
        console.log('showChoiceModal called');
        const isPreviewHidden = vungXemTruoc ? (vungXemTruoc.classList.contains('hidden') || vungXemTruoc.classList.contains('d-none')) : true;
        const isCameraHidden = cameraContainer ? cameraContainer.classList.contains('hidden') : true;
        if (isPreviewHidden && isCameraHidden) {
            if (choiceModal) {
                choiceModal.classList.remove('hidden');
                console.log('Modal shown');
            } else {
                console.error('choiceModal element not found');
            }
        }
    }
    function closeChoiceModal() {
        if (choiceModal) choiceModal.classList.add('hidden');
    }
    async function moCamera() {
        closeChoiceModal();
        if (nhanTaiLen) nhanTaiLen.classList.add('hidden', 'd-none');
        if (vungXemTruoc) vungXemTruoc.classList.add('hidden', 'd-none');
        if (cameraContainer) cameraContainer.classList.remove('hidden');
        if (nutPhanTich) nutPhanTich.disabled = true;
        if (nutDongGop) nutDongGop.disabled = true;
        try {
            mediaStream = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: 'environment' }
            });
            if (videoPreview) videoPreview.srcObject = mediaStream;
        } catch (err) {
            console.error("Lỗi camera:", err);
            alert("Không thể truy cập camera. Vui lòng cấp quyền hoặc sử dụng tải ảnh.");
            dungCamera();
        }
    }
    function dungCamera() {
        if (mediaStream) {
            mediaStream.getTracks().forEach(track => track.stop());
            mediaStream = null;
        }
        if (videoPreview) videoPreview.srcObject = null;
        if (cameraContainer) cameraContainer.classList.add('hidden');
        if (nhanTaiLen) nhanTaiLen.classList.remove('hidden', 'd-none');
    }
    function chupAnh() {
        if (!mediaStream) return;
        if (cameraCanvas && videoPreview) {
            cameraCanvas.width = videoPreview.videoWidth;
            cameraCanvas.height = videoPreview.videoHeight;
            const ctx = cameraCanvas.getContext('2d');
            ctx.drawImage(videoPreview, 0, 0, cameraCanvas.width, cameraCanvas.height);
            cameraCanvas.toBlob(blob => {
                const file = new File([blob], "camera_capture.jpg", { type: "image/jpeg" });
                handleFiles([file]);
                dungCamera();
            }, 'image/jpeg', 0.95);
        }
    }
});
