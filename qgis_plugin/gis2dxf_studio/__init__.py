def classFactory(iface):
    from .plugin import Gis2DxfPlugin
    return Gis2DxfPlugin(iface)
