class ChatMessage {
  final String text;
  final bool isUser;
  final String? imagePath;

  ChatMessage({
    required this.text,
    required this.isUser,
    this.imagePath,
  });

  factory ChatMessage.fromJson(Map<String, dynamic> json) {
    return ChatMessage(
      text: json['text'] as String? ?? '',
      isUser: json['isUser'] as bool? ?? false,
      imagePath: json['imagePath'] as String?,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'text': text,
      'isUser': isUser,
      'imagePath': imagePath,
    };
  }
}
