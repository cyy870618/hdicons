import os
import json
from flask import current_app
from ..models import db
from ..models.icon import Icon

class IconService:
    def __init__(self):
        self.icons_dir = None
        self.categories = ['border-radius', 'circle', 'svg', 'upload']
        self.supported_formats = ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.bmp', '.tiff', '.apng', '.ico', '.tif')
    
    def _get_icons_dir(self):
        if not self.icons_dir:
            self.icons_dir = current_app.config.get('ICONS_DIR')
        return self.icons_dir

    LABELS = {
        'border-radius': '圆角图标',
        'circle': '圆形图标',
        'svg': 'SVG 矢量',
        'upload': '我的上传',
    }

    def _count_images(self, folder):
        if not os.path.isdir(folder):
            return 0
        return len([f for f in os.listdir(folder)
                    if os.path.isfile(os.path.join(folder, f))
                    and f.lower().endswith(self.supported_formats)])

    def get_categories(self):
        """按实际目录动态返回分类列表"""
        icons_dir = self._get_icons_dir()
        items = []
        seen = set()

        imported = os.path.join(icons_dir, 'imported')
        if os.path.isdir(imported):
            for name in sorted(os.listdir(imported)):
                folder = os.path.join(imported, name)
                if not os.path.isdir(folder) or name in seen:
                    continue
                seen.add(name)
                items.append({
                    'name': name,
                    'label': self.LABELS.get(name, name),
                    'builtin': True,
                    'count': self._count_images(folder),
                })

        # 兼容旧版 icons/HD-Icons/<category> 结构
        legacy = os.path.join(icons_dir, 'HD-Icons')
        if os.path.isdir(legacy):
            for name in ('border-radius', 'circle', 'svg'):
                folder = os.path.join(legacy, name)
                if name in seen or not os.path.isdir(folder):
                    continue
                seen.add(name)
                items.append({
                    'name': name,
                    'label': self.LABELS.get(name, name),
                    'builtin': True,
                    'count': self._count_images(folder),
                })

        upload_dir = current_app.config.get('UPLOAD_DIR') or os.path.join(icons_dir, 'upload')
        if 'upload' not in seen and os.path.isdir(upload_dir):
            items.append({
                'name': 'upload',
                'label': '我的上传',
                'builtin': True,
                'count': self._count_images(upload_dir),
            })

        return items

    def _get_categories(self):
        return [c['name'] for c in self.get_categories()]

    def _resolve_folder(self, cat):
        """返回 (目录绝对路径, 子根名)，兼容 imported 与旧 HD-Icons"""
        icons_dir = self._get_icons_dir()
        if cat == 'upload':
            return os.path.join(icons_dir, 'upload'), 'upload'
        imported = os.path.join(icons_dir, 'imported', cat)
        if os.path.isdir(imported):
            return imported, 'imported'
        legacy = os.path.join(icons_dir, 'HD-Icons', cat)
        if os.path.isdir(legacy):
            return legacy, 'HD-Icons'
        return None, None

    def get_icons(self, icon_type='all', category='all', search='', page=1, page_size=100):
        """获取图标列表"""
        icons = []

        categories_to_scan = self._get_categories() if category == 'all' else [category]

        for cat in categories_to_scan:
            folder_path, _ = self._resolve_folder(cat)
            if not folder_path or not os.path.isdir(folder_path):
                continue

            for filename in sorted(os.listdir(folder_path)):
                if not filename.lower().endswith(self.supported_formats):
                    continue
                if search and search.lower() not in filename.lower():
                    continue

                icons.append({
                    'name': os.path.splitext(filename)[0],
                    'filename': filename,
                    'type': 'upload' if cat == 'upload' else 'github',
                    'category': cat,
                    'orig_category': cat,
                    'key': f"{cat}/{filename}",
                })

        # 分页
        total = len(icons)
        start = (page - 1) * page_size
        end = start + page_size

        return icons[start:end], total

    def get_icon_urls(self, icon, base_url):
        """生成图标的各种 URL"""
        cat = icon['category']
        _, root = self._resolve_folder(cat)
        if not root:
            root = 'upload' if cat == 'upload' else 'imported'
        if root == 'upload':
            original_path = f"/icons/upload/{icon['filename']}"
        else:
            original_path = f"/icons/{root}/{cat}/{icon['filename']}"
        thumbnail_path = f"/icons/thumbnails/{cat}/{icon['filename']}"

        # SVG 不需要缩略图
        if icon['filename'].lower().endswith('.svg'):
            thumbnail_path = original_path

        return {
            'original_url': f"{base_url}{original_path}",
            'thumbnail_url': f"{base_url}{thumbnail_path}",
            'copy_url': f"{base_url}{original_path}"
        }
    
    def delete_icon(self, filename: str, user_id: int = None, is_admin: bool = False):
        """删除图标（仅限用户上传的图标）"""
        icons_dir = self._get_icons_dir()
        original_path = os.path.join(icons_dir, 'upload', filename)
        thumbnail_path = os.path.join(icons_dir, 'thumbnails', 'upload', filename)
        
        if not os.path.exists(original_path):
            return False, '文件不存在'
        
        # TODO: 检查权限（通过数据库记录的上传者）
        
        try:
            if os.path.exists(original_path):
                os.remove(original_path)
            if os.path.exists(thumbnail_path):
                os.remove(thumbnail_path)
            return True, None
        except Exception as e:
            return False, str(e)
    
    def update_icon_props(self, icon_id: int, props: dict):
        """更新图标属性"""
        icon = Icon.query.get(icon_id)
        if not icon:
            return None, '图标不存在'
        
        if 'project_name' in props:
            icon.project_name = props['project_name']
        if 'project_url' in props:
            icon.project_url = props['project_url']
        if 'official_site' in props:
            icon.official_site = props['official_site']
        if 'install_guide' in props:
            icon.install_guide = props['install_guide']
        if 'install_video' in props:
            icon.install_video = props['install_video']
        if 'demo_url' in props:
            icon.demo_url = props['demo_url']
        if 'custom_props' in props:
            icon.custom_props = json.dumps(props['custom_props'])
        
        db.session.commit()
        return icon, None
    
    def generate_icons_json(self, icons, base_url):
        """生成图标 JSON（兼容 generate_hd_icons_json.py 格式）"""
        return {
            'name': 'HD-Icons',
            'description': 'By 小迪',
            'icons': [
                {
                    'name': icon['name'],
                    'url': f"{base_url}/{icon['category']}/{icon['filename']}"
                }
                for icon in icons
            ]
        }
