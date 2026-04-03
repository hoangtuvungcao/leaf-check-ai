import 'dart:developer';

import 'package:http/http.dart' as http;
import 'package:pdf/pdf.dart';
import 'package:pdf/widgets.dart' as pw;
import 'package:printing/printing.dart';

import '../core/api_constants.dart';
import '../models/report.dart';

class PdfGenerator {
  static Future<void> generateAndPrintReport(Report report) async {
    final pdf = pw.Document();

    // Load custom font to support Vietnamese
    final ttf = await PdfGoogleFonts.robotoRegular();
    final ttfBold = await PdfGoogleFonts.robotoBold();

    // Load image
    pw.MemoryImage? image;
    if (report.imagePath.isNotEmpty) {
      try {
        final imageUrl = report.imagePath.startsWith('http')
            ? report.imagePath
            : "${ApiConstants.baseUrl}${report.imagePath}";
        final response = await http.get(Uri.parse(imageUrl));
        if (response.statusCode == 200) {
          image = pw.MemoryImage(response.bodyBytes);
        }
      } catch (e) {
        log(e.toString());
      }
    }

    const greenColor = PdfColor.fromInt(0xFF00AA6C);
    const orangeColor = PdfColor.fromInt(0xFFFF5722);
    const greyColor = PdfColor.fromInt(0xFF808080);
    const lightGreyColor = PdfColor.fromInt(0xFFFAFAFA);

    pdf.addPage(
      pw.Page(
        pageFormat: PdfPageFormat.a4,
        theme: pw.ThemeData.withFont(base: ttf, bold: ttfBold),
        build: (context) {
          return pw.Column(
            crossAxisAlignment: pw.CrossAxisAlignment.center,
            children: [
              // Header
              pw.Container(
                padding: const pw.EdgeInsets.all(16),
                decoration: const pw.BoxDecoration(
                  color: greenColor,
                  borderRadius: pw.BorderRadius.all(pw.Radius.circular(8)),
                ),
                child: pw.Row(
                  mainAxisAlignment: pw.MainAxisAlignment.spaceBetween,
                  children: [
                    pw.Text(
                      'Leaf-Check AI',
                      style: pw.TextStyle(
                        fontSize: 24,
                        fontWeight: pw.FontWeight.bold,
                        color: PdfColors.white,
                      ),
                    ),
                    pw.Column(
                      crossAxisAlignment: pw.CrossAxisAlignment.end,
                      children: [
                        // ... (previous content preserved)
                        pw.Text(
                          'PHIẾU KẾT QUẢ',
                          style: const pw.TextStyle(
                            fontSize: 14,
                            color: PdfColor(1, 1, 1, 0.9),
                          ),
                        ),
                        pw.Text(
                          '#${report.id}',
                          style: pw.TextStyle(
                            fontSize: 14,
                            fontWeight: pw.FontWeight.bold,
                            color: PdfColors.white,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              pw.SizedBox(height: 20),

              // Date
              pw.Align(
                alignment: pw.Alignment.topRight,
                child: pw.Text(
                  'Ngày: ${report.createdAt.toString().split('.')[0]}',
                  style: const pw.TextStyle(color: greyColor, fontSize: 10),
                ),
              ),
              pw.SizedBox(height: 10),

              // Diagnosis Section
              pw.Container(
                width: double.infinity,
                padding: const pw.EdgeInsets.all(16),
                decoration: pw.BoxDecoration(
                  border: pw.Border.all(
                    color: const PdfColor(0.5, 0.5, 0.5, 0.2),
                  ),
                  borderRadius: const pw.BorderRadius.all(
                    pw.Radius.circular(8),
                  ),
                  color: lightGreyColor,
                ),
                child: pw.Column(
                  crossAxisAlignment: pw.CrossAxisAlignment.start,
                  children: [
                    pw.Row(
                      children: [
                        pw.Container(
                          width: 4,
                          height: 16,
                          color: greenColor,
                          margin: const pw.EdgeInsets.only(right: 8),
                        ),
                        pw.Text(
                          'KẾT QUẢ CHẨN ĐOÁN',
                          style: pw.TextStyle(
                            color: greenColor,
                            fontWeight: pw.FontWeight.bold,
                          ),
                        ),
                      ],
                    ),
                    pw.SizedBox(height: 12),
                    pw.Row(
                      crossAxisAlignment: pw.CrossAxisAlignment.start,
                      children: [
                        if (image != null)
                          pw.Container(
                            width: 120,
                            height: 120,
                            margin: const pw.EdgeInsets.only(right: 16),
                            child: pw.ClipRRect(
                              horizontalRadius: 8,
                              verticalRadius: 8,
                              child: pw.Image(image, fit: pw.BoxFit.cover),
                            ),
                          ),
                        pw.Expanded(
                          child: pw.Column(
                            crossAxisAlignment: pw.CrossAxisAlignment.start,
                            children: [
                              pw.Text(
                                report.diseaseName,
                                style: pw.TextStyle(
                                  fontSize: 22,
                                  color: orangeColor,
                                  fontWeight: pw.FontWeight.bold,
                                ),
                              ),
                              pw.SizedBox(height: 4),
                              pw.Text(
                                'Độ tin cậy: ${(report.confidence * 100).toStringAsFixed(1)}%',
                                style: pw.TextStyle(
                                  color: orangeColor,
                                  fontWeight: pw.FontWeight.bold,
                                ),
                              ),
                              if (report.yoloTime != null)
                                pw.Text(
                                  'Thời gian xử lý: ${report.yoloTime!.toStringAsFixed(3)}s',
                                  style: const pw.TextStyle(
                                    fontSize: 10,
                                    color: PdfColors.grey,
                                  ),
                                ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              pw.SizedBox(height: 20),

              // Treatment Section
              pw.Container(
                width: double.infinity,
                padding: const pw.EdgeInsets.all(16),
                decoration: pw.BoxDecoration(
                  border: pw.Border.all(
                    color: const PdfColor(0.5, 0.5, 0.5, 0.2),
                  ),
                  borderRadius: const pw.BorderRadius.all(
                    pw.Radius.circular(8),
                  ),
                ),
                child: pw.Column(
                  crossAxisAlignment: pw.CrossAxisAlignment.start,
                  children: [
                    pw.Row(
                      children: [
                        pw.Container(
                          width: 4,
                          height: 16,
                          color: greenColor,
                          margin: const pw.EdgeInsets.only(right: 8),
                        ),
                        pw.Text(
                          'PHÁC ĐỒ ĐIỀU TRỊ',
                          style: pw.TextStyle(
                            color: greenColor,
                            fontWeight: pw.FontWeight.bold,
                          ),
                        ),
                      ],
                    ),
                    pw.SizedBox(height: 12),
                    _parseMarkdown(report.treatmentSummary, ttf, ttfBold),
                  ],
                ),
              ),

              pw.Spacer(),
              pw.Divider(color: const PdfColor(0.5, 0.5, 0.5, 0.5)),
              pw.SizedBox(height: 8),
              pw.Text(
                'Kết quả này được tạo tự động bởi AI và chỉ mang tính chất tham khảo\nVui lòng tham vấn ý kiến kỹ sư nông nghiệp trước khi sử dụng thuốc bảo vệ thực vật.\nLeaf-Check AI | Liên hệ: support@bacsycay.click',
                style: const pw.TextStyle(fontSize: 10, color: PdfColors.grey),
                textAlign: pw.TextAlign.center,
              ),
            ],
          );
        },
      ),
    );

    await Printing.layoutPdf(
      onLayout: (format) async => pdf.save(),
      name: 'Leaf-Check-Report-${report.id}.pdf',
    );
  }

  static pw.Widget _parseMarkdown(String text, pw.Font regular, pw.Font bold) {
    // ... (implementation same as before)
    if (text.isEmpty) return pw.Text('');

    final List<pw.TextSpan> spans = [];
    final RegExp exp = RegExp(r'\*\*(.*?)\*\*');
    int lastIndex = 0;

    for (final match in exp.allMatches(text)) {
      if (match.start > lastIndex) {
        spans.add(
          pw.TextSpan(
            text: text.substring(lastIndex, match.start),
            style: pw.TextStyle(font: regular, fontSize: 12),
          ),
        );
      }
      spans.add(
        pw.TextSpan(
          text: match.group(1),
          style: pw.TextStyle(
            font: bold,
            fontSize: 12,
            fontWeight: pw.FontWeight.bold,
          ),
        ),
      );
      lastIndex = match.end;
    }

    if (lastIndex < text.length) {
      spans.add(
        pw.TextSpan(
          text: text.substring(lastIndex),
          style: pw.TextStyle(font: regular, fontSize: 12),
        ),
      );
    }

    return pw.RichText(text: pw.TextSpan(children: spans));
  }
}
