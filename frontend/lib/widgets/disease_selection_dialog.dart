import 'package:flutter/material.dart';

class DiseaseSelectionDialog extends StatefulWidget {
  final List<String> diseases;
  final String? initialSelection;

  const DiseaseSelectionDialog({
    super.key,
    required this.diseases,
    this.initialSelection,
  });

  @override
  State<DiseaseSelectionDialog> createState() => _DiseaseSelectionDialogState();
}

class _DiseaseSelectionDialogState extends State<DiseaseSelectionDialog> {
  final TextEditingController _searchController = TextEditingController();
  List<String> _filteredDiseases = [];

  @override
  void initState() {
    super.initState();
    print(
        'DiseaseSelectionDialog initialized with ${widget.diseases.length} diseases');
    _filteredDiseases = widget.diseases;
    _searchController.addListener(_onSearchChanged);
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  void _onSearchChanged() {
    final query = _searchController.text.toLowerCase();
    setState(() {
      _filteredDiseases = widget.diseases
          .where((disease) => disease.toLowerCase().contains(query))
          .toList();
    });
  }

  @override
  Widget build(BuildContext context) {
    return Dialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Container(
        padding: const EdgeInsets.all(16),
        height: 600, // Fixed height or max height
        constraints: const BoxConstraints(maxWidth: 400),
        child: Column(
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  "Chọn Bệnh",
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                ),
                IconButton(
                  icon: const Icon(Icons.close),
                  onPressed: () => Navigator.of(context).pop(),
                ),
              ],
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _searchController,
              decoration: InputDecoration(
                hintText: "Tìm kiếm tên bệnh...",
                prefixIcon: const Icon(Icons.search),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(8),
                ),
                contentPadding: const EdgeInsets.symmetric(horizontal: 16),
              ),
            ),
            const SizedBox(height: 12),
            Expanded(
              child: Column(
                children: [
                  if (_searchController.text.isNotEmpty &&
                      !_filteredDiseases.any((d) =>
                          d.toLowerCase() ==
                          _searchController.text.toLowerCase()))
                    ListTile(
                      leading: const Icon(Icons.add_circle_outline,
                          color: Colors.blue),
                      title: Text("Đề xuất mới: \"${_searchController.text}\""),
                      subtitle: const Text("Gửi để giúp AI học loại bệnh này"),
                      onTap: () =>
                          Navigator.of(context).pop(_searchController.text),
                    ),
                  if (_searchController.text.isNotEmpty &&
                      !_filteredDiseases.any((d) =>
                          d.toLowerCase() ==
                          _searchController.text.toLowerCase()))
                    const Divider(),
                  Expanded(
                    child: _filteredDiseases.isEmpty
                        ? const Center(child: Text("Không tìm thấy kết quả"))
                        : ListView.separated(
                            itemCount: _filteredDiseases.length,
                            separatorBuilder: (_, __) =>
                                const Divider(height: 1),
                            itemBuilder: (context, index) {
                              final disease = _filteredDiseases[index];
                              final isSelected =
                                  disease == widget.initialSelection;
                              return InkWell(
                                onTap: () => Navigator.of(context).pop(disease),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(
                                      vertical: 12, horizontal: 8),
                                  color: isSelected
                                      ? Colors.green.withOpacity(0.1)
                                      : null,
                                  child: Row(
                                    children: [
                                      Expanded(
                                        child: Text(
                                          disease,
                                          style: TextStyle(
                                            fontWeight: isSelected
                                                ? FontWeight.bold
                                                : FontWeight.normal,
                                            color: isSelected
                                                ? Colors.green
                                                : Colors.black87,
                                          ),
                                        ),
                                      ),
                                      if (isSelected)
                                        const Icon(Icons.check,
                                            color: Colors.green, size: 20),
                                    ],
                                  ),
                                ),
                              );
                            },
                          ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
