/**
 * 专门处理文件上传逻辑的模块
 * 职责：管理文件选择、提供已选文件列表、重置文件状态
 */
window.ChatFileHandler = (function() {
    let fileInput = null;

    // 初始化文件输入框
    function init() {
        if (fileInput) return; // 防止重复初始化

        fileInput = document.createElement('input');
        fileInput.type = 'file';
        fileInput.multiple = true;
        fileInput.style.display = 'none';
        fileInput.accept = "image/*, .pdf, .doc, .docx, .txt, .xlsx, .xls";
        document.body.appendChild(fileInput);

        const attachBtn = document.getElementById('attach-btn');
        const textarea = document.getElementById('chat-input');

        if (attachBtn) {
            attachBtn.onclick = () => fileInput.click();
        }

        // 选中文件后的 UI 反馈
        fileInput.onchange = (e) => {
            const files = e.target.files;
            if (files.length > 0 && textarea) {
                textarea.placeholder = `已选择 ${files.length} 个文件，准备发送...`;
            }
        };
    }

    // 获取当前选中的文件列表
    function getFiles() {
        return fileInput ? fileInput.files : [];
    }

    // 清空已选文件
    function clear() {
        if (fileInput) {
            fileInput.value = '';
        }
    }

    // 页面加载完成后自动初始化
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    // 暴露接口给 chat.js 使用
    return {
        getFiles: getFiles,
        clear: clear
    };
})();