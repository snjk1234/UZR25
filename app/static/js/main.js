رد الخادم بعد الحفظ: {status: 'success', message: '...', new_row: [...]}رد الخادم بعد الحفظ: {status: 'success', message: '...', new_row: [...]}رد الخادم بعد الحفظ: {status: 'success', message: '...', new_row: [...]}رد الخادم بعد الحفظ: {status: 'success', message: '...', new_row: [...]}// Real-time updates
function setupWebSocket() {
    const ws = new WebSocket('ws://' + window.location.host + '/ws');
    
    ws.onmessage = function(event) {
        const data = JSON.parse(event.data);
        if (data.type === 'update') {
            // Handle real-time updates
            updateUI(data);
        }
    };
    
    ws.onclose = function() {
        // Attempt to reconnect after a delay
        setTimeout(setupWebSocket, 3000);
    };
}

function updateUI(data) {
    // Update UI elements based on the received data
    if (data.section && data.values) {
        // Update form or table data
        const elements = document.querySelectorAll(`[data-section="${data.section}"]`);
        elements.forEach(element => {
            // Update element content
            if (element.tagName === 'INPUT') {
                element.value = data.values[element.name] || '';
            }
        });
    }
}

// Form validation
function validateForm(form) {
    const inputs = form.querySelectorAll('input[required]');
    let isValid = true;
    
    inputs.forEach(input => {
        if (!input.value.trim()) {
            isValid = false;
            input.classList.add('is-invalid');
        } else {
            input.classList.remove('is-invalid');
        }
    });
    
    return isValid;
}

// Export functionality
function exportData(format) {
    const url = `/export/${format}`;
    fetch(url)
        .then(response => response.blob())
        .then(blob => {
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `data-export.${format}`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            a.remove();
        })
        .catch(error => {
            console.error('Export error:', error);
            alert('حدث خطأ أثناء تصدير البيانات');
        });
}

// --- تعديل وحذف الصفوف في جدول البيانات ---
let editingRowIndex = null;

document.addEventListener('click', function(e) {
    // حذف صف
    if (e.target.classList.contains('delete-row')) {
        const tr = e.target.closest('tr');
        if (!tr) return;
        if (!confirm('هل أنت متأكد من حذف هذا الصف؟')) return;
        const rowIndex = Array.from(tr.parentNode.children).indexOf(tr);
        fetch(window.location.pathname + '/delete', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ row_index: rowIndex })
        })
        .then(resp => resp.json())
        .then(data => {
            if (data.status === 'success') {
                fetch(window.location.pathname + '?ajax=1')
                    .then(resp => resp.text())
                    .then(html => {
                        const parser = new DOMParser();
                        const doc = parser.parseFromString(html, 'text/html');
                        const newTbody = doc.getElementById('tableBody');
                        if (newTbody) {
                            document.getElementById('tableBody').innerHTML = newTbody.innerHTML;
                        }
                    });
            } else {
                alert(data.message || 'حدث خطأ أثناء الحذف');
            }
        });
    }
    // تعديل صف
    if (e.target.classList.contains('edit-row')) {
        const tr = e.target.closest('tr');
        if (!tr) return;
        const tds = tr.querySelectorAll('td');
        // تأكد من وجود الحقول المطلوبة في الصفحة
        try {
            document.getElementById('تسلسل').value = tds[0].textContent.trim();
            document.getElementById('الاسم').value = tds[1].textContent.trim();
            document.getElementById('الاسم_الإنجليزي').value = tds[2].textContent.trim();
            document.getElementById('كلمة_السر').value = tds[3].textContent.trim();
            document.getElementById('القسم').value = tds[4].textContent.trim();
            document.getElementById('اسم المشرف').value = tds[5].textContent.trim();
            document.getElementById('الاتصال').value = tds[6].textContent.trim();
            document.getElementById('ملاحظات').value = tds[7].textContent.trim();
        } catch (err) {}
        editingRowIndex = Array.from(tr.parentNode.children).indexOf(tr);
        tr.classList.add('table-warning');
        alert('تم تعبئة الحقول ويمكنك الآن التعديل ثم الحفظ');
    }
});

// Initialize tooltips and other Bootstrap components
document.addEventListener('DOMContentLoaded', function() {
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Setup WebSocket connection for real-time updates
    setupWebSocket();
});