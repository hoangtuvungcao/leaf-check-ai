import 'dart:developer';
import 'dart:io';
import 'package:flutter/foundation.dart' show kIsWeb, defaultTargetPlatform;
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:leaf_check_mobile/core/api_client.dart';
import 'package:provider/provider.dart';
import '../core/app_theme.dart';
import '../core/auth_provider.dart';
import '../models/chat_message.dart';

class PopupChatWidget extends StatefulWidget {
  const PopupChatWidget({super.key});

  @override
  State<PopupChatWidget> createState() => _PopupChatWidgetState();
}

class _PopupChatWidgetState extends State<PopupChatWidget> {
  bool _isOpen = false;
  final TextEditingController _controller = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  final FocusNode _focusNode = FocusNode();
  final ApiClient _apiClient = ApiClient();
  final ImagePicker _picker = ImagePicker();

  final List<ChatMessage> _messages = [
    ChatMessage(
      text: '''
👋 Xin chào! Tôi là chuyên gia AI

Tôi có thể giúp bạn:
- Chẩn đoán bệnh cây trồng  
- Tư vấn cách xử lý bệnh  
- Hướng dẫn chăm sóc cây  
- Lập lịch bón phân, tưới nước  

**Hãy hỏi tôi bất cứ điều gì!**
''',
      isUser: false,
    ),
  ];

  bool _isLoading = false;

  @override
  void initState() {
    super.initState();
    _focusNode.addListener(() {
      if (_focusNode.hasFocus) {
        _scrollToBottom();
      }
    });
  }

  void _toggleChat() {
    if (!mounted) return;
    setState(() {
      _isOpen = !_isOpen;
    });
    if (_isOpen) {
      _scrollToBottom();
    }
  }

  void _clearChat() {
    if (!mounted) return;
    setState(() {
      _messages.clear();
      _messages.add(ChatMessage(
        text: '''
👋 Xin chào! Tôi là chuyên gia AI

Tôi có thể giúp bạn:
- Chẩn đoán bệnh cây trồng  
- Tư vấn cách xử lý bệnh  
- Hướng dẫn chăm sóc cây  
''',
        isUser: false,
      ));
    });
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _sendMessage() async {
    final text = _controller.text.trim();
    if (text.isEmpty) return;

    _controller.clear();
    if (mounted) {
      setState(() {
        _messages.add(ChatMessage(text: text, isUser: true));
        _isLoading = true;
      });
    }
    _scrollToBottom();

    try {
      final List<Map<String, dynamic>> history = _messages.map((m) {
        return {
          'role': m.isUser ? 'user' : 'model',
          'parts': [
            {
              'text': m.text.isEmpty && m.imagePath != null
                  ? "Hãy phân tích bệnh và đưa ra phác đồ điều trị cho ảnh này."
                  : m.text
            }
          ],
        };
      }).toList();

      final response = await _apiClient.sendChatMessage(text, history);

      if (mounted) {
        setState(() {
          _messages.add(ChatMessage(text: response, isUser: false));
          _isLoading = false;
        });
        _scrollToBottom();
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _messages.add(ChatMessage(text: "Lỗi kết nối AI: $e", isUser: false));
          _isLoading = false;
        });
        _scrollToBottom();
      }
    }
  }

  Future<void> _pickImage() async {
    try {
      final XFile? image = await _picker.pickImage(source: ImageSource.gallery);
      if (image == null) return;

      if (mounted) {
        setState(() {
          _messages.add(ChatMessage(
            text: "",
            isUser: true,
            imagePath: image.path,
          ));
          _isLoading = true;
        });
      }
      _scrollToBottom();

      try {
        final response = await _apiClient.analyzeImageWithChatbot(image);

        if (mounted) {
          setState(() {
            _messages.add(ChatMessage(text: response, isUser: false));
            _isLoading = false;
          });
          _scrollToBottom();
        }
      } catch (e) {
        if (mounted) {
          setState(() {
            _messages
                .add(ChatMessage(text: "Lỗi phân tích: $e", isUser: false));
            _isLoading = false;
          });
          _scrollToBottom();
        }
      }
    } catch (e) {
      log("Error picking image: $e");
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    _scrollController.dispose();
    _focusNode.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final bottomPadding = MediaQuery.of(context).viewInsets.bottom;
    final screenHeight = MediaQuery.of(context).size.height;
    final double maxChatHeight = screenHeight - bottomPadding - 140;

    final bool isWebMobile = kIsWeb &&
        (defaultTargetPlatform == TargetPlatform.android ||
            defaultTargetPlatform == TargetPlatform.iOS);
    final double chatHeight =
        maxChatHeight < 200 ? 200 : (maxChatHeight < 500 ? maxChatHeight : 500);

    final double screenWidth = MediaQuery.of(context).size.width;
    final double chatWidth =
        screenWidth > 400 ? (isWebMobile ? 360 : 340) : (screenWidth - 48);

    return Consumer<AuthProvider>(
      builder: (context, auth, _) {
        if (!auth.isAuthenticated) return const SizedBox.shrink();

        return Material(
          type: MaterialType.transparency,
          child: Align(
            alignment: Alignment.bottomRight,
            child: Padding(
              padding: EdgeInsets.only(bottom: 24 + bottomPadding, right: 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (_isOpen)
                    Container(
                      width: chatWidth,
                      height: chatHeight,
                      margin: const EdgeInsets.only(bottom: 16),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(24),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withValues(alpha: 0.2),
                            blurRadius: 24,
                            offset: const Offset(0, 8),
                          ),
                        ],
                      ),
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(24),
                        child: Column(
                          children: [
                            Container(
                              padding: const EdgeInsets.all(16),
                              decoration: const BoxDecoration(
                                gradient: AppTheme.primaryGradient,
                              ),
                              child: Row(
                                children: [
                                  const CircleAvatar(
                                    backgroundColor: Colors.white24,
                                    child: Icon(Icons.psychology_rounded,
                                        color: Colors.white, size: 20),
                                  ),
                                  const SizedBox(width: 12),
                                  const Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        "Chuyên Gia AI",
                                        style: TextStyle(
                                            color: Colors.white,
                                            fontWeight: FontWeight.bold,
                                            fontSize: 15),
                                      ),
                                      Text(
                                        "Tư vấn cây trồng",
                                        style: TextStyle(
                                            color: Colors.white70,
                                            fontSize: 11),
                                      ),
                                    ],
                                  ),
                                  const Spacer(),
                                  IconButton(
                                    icon: const Icon(Icons.refresh_rounded,
                                        color: Colors.white, size: 20),
                                    onPressed: _clearChat,
                                    padding: EdgeInsets.zero,
                                    constraints: const BoxConstraints(),
                                  ),
                                  const SizedBox(width: 8),
                                  IconButton(
                                    icon: const Icon(Icons.close_rounded,
                                        color: Colors.white, size: 20),
                                    onPressed: _toggleChat,
                                    padding: EdgeInsets.zero,
                                    constraints: const BoxConstraints(),
                                  ),
                                ],
                              ),
                            ),
                            Expanded(
                              child: Container(
                                color: const Color(0xFFF8F9FA),
                                child: ListView.builder(
                                  controller: _scrollController,
                                  padding: const EdgeInsets.all(16),
                                  itemCount: _messages.length,
                                  itemBuilder: (context, index) =>
                                      _buildMessageBubble(_messages[index]),
                                ),
                              ),
                            ),
                            if (_isLoading)
                              const LinearProgressIndicator(
                                backgroundColor: Colors.transparent,
                                color: AppTheme.primary,
                                minHeight: 2,
                              ),
                            Container(
                              padding: const EdgeInsets.all(12),
                              decoration: const BoxDecoration(
                                color: Colors.white,
                                border: Border(
                                    top: BorderSide(color: Color(0xFFF0F0F0))),
                              ),
                              child: Row(
                                children: [
                                  IconButton(
                                    icon: const Icon(Icons.add_a_photo_rounded,
                                        color: Colors.grey),
                                    onPressed: _isLoading ? null : _pickImage,
                                  ),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: Container(
                                      padding: const EdgeInsets.symmetric(
                                          horizontal: 16),
                                      decoration: BoxDecoration(
                                        color: const Color(0xFFF1F3F4),
                                        borderRadius: BorderRadius.circular(24),
                                      ),
                                      child: TextField(
                                        controller: _controller,
                                        focusNode: _focusNode,
                                        style: const TextStyle(
                                            fontSize: 14, color: Colors.black),
                                        maxLines: 3,
                                        minLines: 1,
                                        keyboardType: TextInputType.multiline,
                                        textInputAction: TextInputAction.send,
                                        onSubmitted: (_) =>
                                            _isLoading ? null : _sendMessage(),
                                        decoration: const InputDecoration(
                                          hintText: "Đặt câu hỏi...",
                                          hintStyle:
                                              TextStyle(color: Colors.grey),
                                          border: InputBorder.none,
                                          isDense: true,
                                          contentPadding:
                                              EdgeInsets.symmetric(vertical: 8),
                                        ),
                                      ),
                                    ),
                                  ),
                                  const SizedBox(width: 8),
                                  InkWell(
                                    onTap: _isLoading ? null : _sendMessage,
                                    child: Container(
                                      padding: const EdgeInsets.all(8),
                                      decoration: const BoxDecoration(
                                        gradient: AppTheme.primaryGradient,
                                        shape: BoxShape.circle,
                                      ),
                                      child: const Icon(Icons.send_rounded,
                                          color: Colors.white, size: 18),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  GestureDetector(
                    onTap: _toggleChat,
                    child: Container(
                      width: 60,
                      height: 60,
                      decoration: BoxDecoration(
                        gradient: AppTheme.primaryGradient,
                        shape: BoxShape.circle,
                        boxShadow: [
                          BoxShadow(
                            color: AppTheme.primary.withValues(alpha: 0.4),
                            blurRadius: 12,
                            offset: const Offset(0, 4),
                          ),
                        ],
                      ),
                      child: Icon(
                        _isOpen
                            ? Icons.keyboard_arrow_down_rounded
                            : Icons.chat_bubble_rounded,
                        color: Colors.white,
                        size: 28,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _buildMessageBubble(ChatMessage message) {
    bool isUser = message.isUser;
    bool hasImage = message.imagePath != null;
    bool hasText = message.text.trim().isNotEmpty;

    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.only(bottom: 12),
        constraints: const BoxConstraints(maxWidth: 240),
        child: Column(
          crossAxisAlignment:
              isUser ? CrossAxisAlignment.end : CrossAxisAlignment.start,
          children: [
            if (hasImage)
              Container(
                margin: const EdgeInsets.only(bottom: 6),
                width: 140,
                height: 140,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(16),
                  color: Colors.grey[200],
                  border: Border.all(color: Colors.white, width: 2),
                  boxShadow: [
                    BoxShadow(
                        color: Colors.black.withValues(alpha: 0.1),
                        blurRadius: 4),
                  ],
                ),
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(14),
                  child: kIsWeb
                      ? Image.network(message.imagePath!, fit: BoxFit.cover)
                      : Image.file(File(message.imagePath!), fit: BoxFit.cover),
                ),
              ),
            if (hasText)
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                decoration: BoxDecoration(
                  color: isUser ? AppTheme.primary : Colors.white,
                  borderRadius: BorderRadius.only(
                    topLeft: const Radius.circular(18),
                    topRight: const Radius.circular(18),
                    bottomLeft: isUser
                        ? const Radius.circular(18)
                        : const Radius.circular(4),
                    bottomRight: isUser
                        ? const Radius.circular(4)
                        : const Radius.circular(18),
                  ),
                  boxShadow: [
                    BoxShadow(
                        color: Colors.black.withValues(alpha: 0.05),
                        blurRadius: 4,
                        offset: const Offset(0, 2)),
                  ],
                ),
                child: isUser
                    ? Text(message.text,
                        style: const TextStyle(
                            color: Colors.white, fontSize: 13.5))
                    : MarkdownBody(
                        data: message.text,
                        styleSheet: MarkdownStyleSheet(
                          p: const TextStyle(
                              color: Color(0xFF2D3436),
                              fontSize: 13.5,
                              height: 1.4),
                          strong: const TextStyle(
                              fontWeight: FontWeight.bold,
                              color: Color(0xFF2D3436)),
                        ),
                      ),
              ),
          ],
        ),
      ),
    );
  }
}
