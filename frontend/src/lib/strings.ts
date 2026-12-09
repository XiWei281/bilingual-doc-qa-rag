// Every UI string lives here (NFR-4). The UI is Vietnamese only.
export const strings = {
  appName: "Hỏi đáp tài liệu",
  appTagline: "Hỏi đáp tiếng Việt và tiếng Anh dựa trên tài liệu của bạn",
  nav: {
    chat: "Hỏi đáp",
    documents: "Tài liệu",
    openMenu: "Mở menu",
  },
  documents: {
    title: "Tài liệu",
    subtitle: "Câu trả lời chỉ dựa trên các tài liệu ở trạng thái Sẵn sàng.",
    dropzone: "Kéo thả file vào đây",
    dropzoneOr: "hoặc",
    choose: "Chọn file",
    dropzoneHint: "PDF, DOCX, XLSX, TXT, MD · tối đa {mb} MB mỗi file",
    uploading: "Đang tải lên {name}…",
    uploaded: "Đã tải lên {name}",
    empty: "Chưa có tài liệu nào. Tải file đầu tiên lên để bắt đầu hỏi.",
    loadFailed: "Không tải được danh sách tài liệu",
    columns: {
      name: "Tên file",
      size: "Dung lượng",
      chunks: "Số đoạn",
      status: "Trạng thái",
      uploadedAt: "Ngày tải lên",
      actions: "Thao tác",
    },
    status: {
      processing: "Đang xử lý",
      ready: "Sẵn sàng",
      failed: "Lỗi",
    },
    delete: "Xóa tài liệu",
    deleteTitle: "Xóa \"{name}\"?",
    deleteBody:
      "File gốc và mọi đoạn văn của nó sẽ bị xóa. Các câu trả lời cũ vẫn giữ đoạn trích đã lưu.",
    deleteConfirm: "Xóa tài liệu",
    deleted: "Đã xóa {name}",
    deleteFailed: "Không xóa được tài liệu",
  },
  chat: {
    newConversation: "Cuộc hội thoại mới",
    history: "Lịch sử",
    noConversations: "Chưa có cuộc hội thoại nào.",
    emptyTitle: "Hỏi về tài liệu của bạn",
    emptyBody:
      "Hỏi bằng tiếng Việt hoặc tiếng Anh. Mỗi ý trong câu trả lời kèm số [n] trỏ tới đoạn gốc.",
    placeholder: "Nhập câu hỏi…",
    send: "Gửi câu hỏi",
    stop: "Dừng trả lời",
    you: "Bạn",
    sources: "Nguồn",
    page: "Trang {page}",
    sheet: "Sheet {sheet}",
    ocr: "OCR",
    deletedDoc: "Tài liệu đã bị xóa",
    stopped: "Đã dừng",
    goToDocuments: "Tải tài liệu lên",
    loadFailed: "Không mở được cuộc hội thoại",
    tooLong: "Câu hỏi tối đa {max} ký tự",
    rename: "Đổi tên",
    renameTitle: "Đổi tên cuộc hội thoại",
    renameSave: "Lưu tên",
    cancel: "Hủy",
    delete: "Xóa",
    deleteTitle: "Xóa cuộc hội thoại này?",
    deleteBody: "Mọi tin nhắn trong cuộc hội thoại sẽ bị xóa vĩnh viễn.",
    deleteConfirm: "Xóa hội thoại",
    actions: "Tùy chọn hội thoại",
  },
  access: {
    title: "Nhập mã truy cập",
    description: "App này cần mã truy cập. Hỏi chủ app để lấy mã.",
    label: "Mã truy cập",
    submit: "Vào app",
  },
  errors: {
    network: "Không kết nối được máy chủ",
    generic: "Đã có lỗi, thử lại sau",
  },
} as const;

/** Replace {key} placeholders in a string. */
export function format(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key) => String(values[key] ?? `{${key}}`));
}
