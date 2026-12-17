import 'dart:typed_data';
import 'dart:convert';
import 'dart:io';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

void main() => runApp(const Gis2DxfApp());

class Gis2DxfApp extends StatelessWidget {
  const Gis2DxfApp({super.key});
  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'GIS2DXF Studio',
      debugShowCheckedModeBanner: false,
      themeMode: ThemeMode.system,
      theme: ThemeData(colorSchemeSeed: const Color(0xFF006D77), useMaterial3: true, brightness: Brightness.light),
      darkTheme: ThemeData(colorSchemeSeed: const Color(0xFF006D77), useMaterial3: true, brightness: Brightness.dark),
      home: const ConverterHomePage(),
    );
  }
}

class ConverterHomePage extends StatefulWidget {
  const ConverterHomePage({super.key});
  @override
  State<ConverterHomePage> createState() => _ConverterHomePageState();
}

class _ConverterHomePageState extends State<ConverterHomePage> {
  List<String> _selectedFiles = [];
  List<String> _availableColumns = [];
  List<Map<String, dynamic>> _inspectedLayers = [];
  String? _selectedLabelField;
  String? _selectedLayerField;
  final _textHeightCtrl = TextEditingController(text: '2.0');
  final _epsgCtrl = TextEditingController();

  Process? _activeProcess;
  bool _isInspecting = false;
  bool _isExporting = false;
  bool _wasKilled = false;
  double _progress = 0.0;
  String _statusMessage = 'Select one or more GIS files (.kmz, .gpkg, .shp, .geojson) to begin.';
  Map<String, dynamic>? _lastResult;

  String get _projectRoot {
    final exeDir = File(Platform.resolvedExecutable).parent.path;
    if (File('$exeDir/gis2dxf-engine').existsSync() || File('$exeDir/gis2dxf-engine.exe').existsSync() || File('$exeDir/backend_cli/engine.py').existsSync()) return exeDir;
    return Directory.current.parent.path;
  }
  String get _frozenEngine {
    final exeName = Platform.isWindows ? 'gis2dxf-engine.exe' : 'gis2dxf-engine';
    return '$_projectRoot/$exeName';
  }
  String get _pythonExe {
    if (File(_frozenEngine).existsSync()) return _frozenEngine;
    final linux = '$_projectRoot/venv/bin/python';
    final win = '$_projectRoot\\venv\\Scripts\\python.exe';
    if (File(linux).existsSync()) return linux;
    if (File(win).existsSync()) return win;
    return Platform.isWindows ? 'python' : 'python3';
  }
  List<String> _buildArgs(List<String> subArgs) {
    if (File(_frozenEngine).existsSync()) return subArgs;
    return ['$_projectRoot/backend_cli/engine.py', ...subArgs];
  }
  String get _logFilePath => '$_projectRoot/logs/gis2dxf_studio.log';

  void _killActiveProcess() {
    if (_activeProcess != null) {
      _wasKilled = true;
      _activeProcess!.kill(ProcessSignal.sigkill);
      _activeProcess = null;
      setState(() {
        _isInspecting = false;
        _isExporting = false;
        _progress = 0.0;
        _statusMessage = 'Process stopped by user.';
      });
    }
  }

  Future<void> _showLogDialog() async {
    String logText = 'No log file found yet at $_logFilePath';
    final file = File(_logFilePath);
    if (file.existsSync()) {
      final lines = await file.readAsLines();
      logText = lines.reversed.take(60).toList().reversed.join('\n');
    }
    if (!mounted) return;
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Backend Activity & Error Log (Latest 60 lines)'),
        content: SizedBox(
          width: 720,
          height: 400,
          child: SingleChildScrollView(
            child: SelectableText(
              logText.isEmpty ? 'Log file is currently empty.' : logText,
              style: const TextStyle(fontFamily: 'monospace', fontSize: 12),
            ),
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close')),
        ],
      ),
    );
  }
  Future<void> _pickFiles() async {
    final res = await FilePicker.pickFiles(
      dialogTitle: 'Select GIS Files to Convert to DXF',
      type: FileType.custom,
      allowedExtensions: ['kmz', 'kml', 'gpkg', 'shp', 'geojson', 'json'],
    );
    if (res.isEmpty) return;
    setState(() {
      _selectedFiles = res.map((f) => f.path).whereType<String>().toList();
      _availableColumns = [];
      _inspectedLayers = [];
      _selectedLabelField = null;
      _selectedLayerField = null;
      _lastResult = null;
      _wasKilled = false;
      _isInspecting = true;
      _statusMessage = 'Inspecting layers and attribute columns...';
    });
    await _inspectFiles();
  }

  Future<void> _inspectFiles() async {
    try {
      final proc = await Process.start(_pythonExe, _buildArgs(['inspect', '--input', ..._selectedFiles]));
      _activeProcess = proc;
      final outStr = await proc.stdout.transform(utf8.decoder).join();
      final errStr = await proc.stderr.transform(utf8.decoder).join();
      final code = await proc.exitCode;
      _activeProcess = null;

      if (_wasKilled) return;
      if (code != 0) throw Exception(errStr.isEmpty ? 'Process exited with code $code' : errStr);

      final data = jsonDecode(outStr) as Map<String, dynamic>;
      final cols = <String>{};
      final layers = <Map<String, dynamic>>[];
      for (final f in (data['files'] as List<dynamic>? ?? [])) {
        for (final lyr in (f['layers'] as List<dynamic>? ?? [])) {
          layers.add({
            'file': f['file'] ?? '',
            'layer_name': lyr['layer_name'],
            'geometry_types': (lyr['geometry_types'] as List<dynamic>? ?? []).join(', '),
            'crs': lyr['crs'] ?? 'Unknown',
          });
          for (final c in (lyr['columns'] as List<dynamic>? ?? [])) {
            cols.add(c.toString());
          }
        }
      }
      setState(() {
        _availableColumns = cols.toList()..sort();
        _inspectedLayers = layers;
        _statusMessage = 'Ready to export ${layers.length} layer(s) from ${_selectedFiles.length} file(s).';
      });
    } catch (e) {
      if (!_wasKilled) setState(() => _statusMessage = 'Inspection failed (check Log): $e');
    } finally {
      _activeProcess = null;
      if (mounted) setState(() => _isInspecting = false);
    }
  }

  Future<void> _startExport() async {
    if (_selectedFiles.isEmpty) return;
    final first = File(_selectedFiles.first);
    final base = first.uri.pathSegments.last.split('.').first;
    final defaultOut = _selectedFiles.length == 1 ? '${base}_converted.dxf' : 'combined_gis_export.dxf';
    final outUri = await FilePicker.saveFile(
      dialogTitle: 'Save Exported DXF File', fileName: defaultOut,
      bytes: Uint8List(0), initialDirectory: first.parent.path,
    );
    if (outUri == null) return;
    final outPath = outUri.toFilePath();
    final finalOut = outPath.toLowerCase().endsWith('.dxf') ? outPath : '$outPath.dxf';
    final args = _buildArgs([
      'export', '--stream', '--input', ..._selectedFiles, '--output', finalOut,
      '--text-height', _textHeightCtrl.text.trim().isEmpty ? '2.0' : _textHeightCtrl.text.trim(),
    ]);
    if (_selectedLabelField != null && _selectedLabelField!.isNotEmpty) args.addAll(['--label-field', _selectedLabelField!]);
    if (_selectedLayerField != null && _selectedLayerField!.isNotEmpty) args.addAll(['--layer-field', _selectedLayerField!]);
    if (_epsgCtrl.text.trim().isNotEmpty) args.addAll(['--epsg', _epsgCtrl.text.trim()]);

    setState(() { _isExporting = true; _wasKilled = false; _progress = 0.05; _statusMessage = 'Starting conversion...'; _lastResult = null; });
    try {
      final proc = await Process.start(_pythonExe, args);
      _activeProcess = proc;
      proc.stdout.transform(utf8.decoder).transform(const LineSplitter()).listen((line) {
        if (line.trim().isEmpty || _wasKilled) return;
        try {
          final ev = jsonDecode(line) as Map<String, dynamic>;
          if (ev['type'] == 'progress') {
            setState(() { _progress = (ev['percent'] as num).toDouble(); _statusMessage = ev['message'] ?? 'Converting...'; });
          } else if (ev['type'] == 'result') {
            setState(() { _lastResult = ev; _progress = 1.0; _statusMessage = 'Export completed successfully!'; });
          }
        } catch (_) {}
      });
      final errBuf = StringBuffer();
      proc.stderr.transform(utf8.decoder).listen(errBuf.write);
      final code = await proc.exitCode;
      if (!_wasKilled && code != 0) {
        setState(() => _statusMessage = 'Export failed (click View Log for details): $errBuf');
      }
    } catch (e) {
      if (!_wasKilled) setState(() => _statusMessage = 'Backend error: $e');
    } finally {
      _activeProcess = null;
      if (mounted) setState(() => _isExporting = false);
    }
  }
  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final isBusy = _isInspecting || _isExporting;
    return Scaffold(
      appBar: AppBar(
        title: const Row(children: [Icon(Icons.layers_outlined), SizedBox(width: 10), Text('GIS2DXF Studio')]),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: OutlinedButton.icon(
              onPressed: _showLogDialog,
              icon: const Icon(Icons.article_outlined, size: 18),
              label: const Text('View Log'),
            ),
          ),
        ],
      ),
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 860),
          child: ListView(padding: const EdgeInsets.all(24), children: [
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: BorderSide(color: cs.outlineVariant)),
              child: Padding(padding: const EdgeInsets.all(20), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                  Text('1. Source GIS Files', style: Theme.of(context).textTheme.titleMedium),
                  FilledButton.icon(onPressed: isBusy ? null : _pickFiles, icon: const Icon(Icons.folder_open), label: Text(_selectedFiles.isEmpty ? 'Browse Files' : 'Change Files')),
                ]),
                const SizedBox(height: 12),
                if (_selectedFiles.isEmpty)
                  Container(
                    width: double.infinity, padding: const EdgeInsets.symmetric(vertical: 28),
                    decoration: BoxDecoration(color: cs.surfaceContainerHighest.withOpacity(0.4), borderRadius: BorderRadius.circular(12)),
                    child: Column(children: [Icon(Icons.upload_file, size: 36, color: cs.primary), const SizedBox(height: 8), const Text('Supports .kmz, .kml, .gpkg, .shp, and .geojson (Batch Multi-Select)')]),
                  )
                else
                  Wrap(spacing: 8, runSpacing: 8, children: _selectedFiles.map((p) => Chip(label: Text(p.split(Platform.pathSeparator).last))).toList()),
                if (_inspectedLayers.isNotEmpty) ...[
                  const Divider(height: 24),
                  Text('Detected Layers (${_inspectedLayers.length})', style: Theme.of(context).textTheme.labelLarge),
                  const SizedBox(height: 6),
                  ..._inspectedLayers.map((l) => Text('• ${l['file']} → ${l['layer_name']} (${l['geometry_types']}) [${l['crs']}]', style: Theme.of(context).textTheme.bodySmall)),
                ],
              ])),
            ),
            const SizedBox(height: 16),
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: BorderSide(color: cs.outlineVariant)),
              child: Padding(padding: const EdgeInsets.all(20), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('2. CAD Layer & Text Mapping', style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 16),
                Row(children: [
                  Expanded(child: DropdownButtonFormField<String>(
                    value: _selectedLabelField,
                    decoration: const InputDecoration(labelText: 'Label Text Column', border: OutlineInputBorder()),
                    items: [const DropdownMenuItem(value: null, child: Text('None')), ..._availableColumns.map((c) => DropdownMenuItem(value: c, child: Text(c)))],
                    onChanged: (_availableColumns.isEmpty || isBusy) ? null : (v) => setState(() => _selectedLabelField = v),
                  )),
                  const SizedBox(width: 16),
                  Expanded(child: DropdownButtonFormField<String>(
                    value: _selectedLayerField,
                    decoration: const InputDecoration(labelText: 'CAD Layer Grouping Column', border: OutlineInputBorder()),
                    items: [const DropdownMenuItem(value: null, child: Text('Default (Per File/Sublayer)')), ..._availableColumns.map((c) => DropdownMenuItem(value: c, child: Text(c)))],
                    onChanged: (_availableColumns.isEmpty || isBusy) ? null : (v) => setState(() => _selectedLayerField = v),
                  )),
                ]),
                const SizedBox(height: 16),
                Row(children: [
                  Expanded(child: TextField(controller: _textHeightCtrl, enabled: !isBusy, decoration: const InputDecoration(labelText: 'CAD Text Height (m)', border: OutlineInputBorder()))),
                  const SizedBox(width: 16),
                  Expanded(child: TextField(controller: _epsgCtrl, enabled: !isBusy, decoration: const InputDecoration(labelText: 'Target EPSG (Blank = Auto UTM)', border: OutlineInputBorder()))),
                ]),
              ])),
            ),
            const SizedBox(height: 16),
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: BorderSide(color: cs.outlineVariant)),
              child: Padding(padding: const EdgeInsets.all(20), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                  Expanded(child: Text(_statusMessage)),
                  const SizedBox(width: 12),
                  if (isBusy)
                    FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: cs.error, foregroundColor: cs.onError),
                      onPressed: _killActiveProcess,
                      icon: const Icon(Icons.stop_circle_outlined),
                      label: const Text('Stop / Kill'),
                    )
                  else
                    FilledButton.icon(
                      onPressed: _selectedFiles.isEmpty ? null : _startExport,
                      icon: const Icon(Icons.rocket_launch),
                      label: const Text('Export to DXF'),
                    ),
                ]),
                if (isBusy || _progress > 0) ...[
                  const SizedBox(height: 16),
                  ClipRRect(borderRadius: BorderRadius.circular(8), child: LinearProgressIndicator(value: _isInspecting ? null : _progress, minHeight: 10)),
                ],
                if (_lastResult != null) ...[
                  const Divider(height: 24),
                  Text('Saved: ${_lastResult!['output_file']}', style: TextStyle(fontWeight: FontWeight.w600, color: cs.primary)),
                  Text('CRS: ${_lastResult!['crs_used']} • Points: ${_lastResult!['summary']['points']} • Polylines: ${_lastResult!['summary']['polylines']} • Polygons: ${_lastResult!['summary']['polygons']} • Labels: ${_lastResult!['summary']['labels']}', style: Theme.of(context).textTheme.bodySmall),
                ],
              ])),
            ),
          ]),
        ),
      ),
    );
  }
}
