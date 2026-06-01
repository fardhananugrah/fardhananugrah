# ================================================================
# DISCOUNT PROGRAM PARSER - Parse dokumen program diskon dari PDF/TXT
# ================================================================

import re
import pdfplumber
from typing import Dict, List, Tuple
from datetime import datetime

class DiscountProgramParser:
    """Parse dokumen program diskon (PDF atau TXT) dan extract rules"""
    
    def __init__(self):
        self.programs = {}  # {program_code: {details}}
        self.product_rules = {}  # {product_name: [rules]}
        self.parsing_log = []
    
    def parse_file(self, filepath: str) -> Dict:
        """Parse file (PDF atau TXT) dan extract program diskon"""
        print(f'📖 Parsing: {filepath}')
        
        if filepath.lower().endswith('.pdf'):
            return self._parse_pdf(filepath)
        elif filepath.lower().endswith(('.txt', '.text')):
            return self._parse_txt(filepath)
        else:
            raise ValueError(f'Format file tidak didukung: {filepath}')
    
    def _parse_pdf(self, filepath: str) -> Dict:
        """Parse PDF program diskon"""
        content = ""
        try:
            with pdfplumber.open(filepath) as pdf:
                for page in pdf.pages:
                    text = page.extract_text() or ""
                    content += text + "\n"
        except Exception as e:
            self.parsing_log.append(f'❌ PDF Error: {e}')
            return {}
        
        return self._parse_content(content)
    
    def _parse_txt(self, filepath: str) -> Dict:
        """Parse TXT program diskon"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            self.parsing_log.append(f'❌ TXT Error: {e}')
            return {}
        
        return self._parse_content(content)
    
    def _parse_content(self, content: str) -> Dict:
        """Parse konten teks dan extract program diskon"""
        
        # Pattern 1: Program dengan header "A05 - INDOFARMA" dll
        program_pattern = r'([A-Z]\d+)\s*(?:-|:)\s*([^\n]+)'
        programs_found = re.findall(program_pattern, content)
        
        for code, name in programs_found:
            if code not in self.programs:
                self.programs[code] = {
                    'code': code,
                    'name': name.strip(),
                    'rules': []
                }
        
        # Pattern 2: Baris dengan format:
        # PRODUK | QTY | DISKON | HARGA JADI
        # atau
        # 2-25 | 17,50% | 109.890 | 99.900
        
        # Cari semua baris dengan angka qty, persen, dan harga
        qty_discount_pattern = r'(\d+)\s*(?:-|–)\s*(\d+).*?(\d+(?:[,\.]\d+)?)\s*%.*?(\d+(?:[\.]\d+)?)'
        matches = re.findall(qty_discount_pattern, content)
        
        # Pattern 3: Produk dengan harga dan gradasi
        product_pattern = r'(\d+)\.\s+([A-Za-z0-9\s\-–,()]+)\s+(\d+(?:[\.]\d+)?)'
        
        # Pattern 4: Simple format "Qty: 2-25, Diskon: 17.5%, Harga: 99.900"
        simple_pattern = r'(?:Qty|JUMLAH|ORDER|PEMBELIAN)\s*:?\s*(\d+)\s*(?:-|–|hingga)\s*(\d+)\s*(?:,|–|:)?\s*(?:DISKON|DISC|%)\s*:?\s*(\d+(?:[,\.]\d+)?)\s*%'
        simple_matches = re.findall(simple_pattern, content, re.IGNORECASE)
        
        for min_qty, max_qty, discount in simple_matches:
            rule = {
                'min_qty': int(min_qty),
                'max_qty': int(max_qty),
                'discount': float(discount.replace(',', '.')),
                'type': 'range'
            }
            self.parsing_log.append(f'✅ Found: Qty {min_qty}-{max_qty} → {discount}%')
        
        # Pattern 5: Format dengan ">=", ">"
        open_pattern = r'(?:>=|≥|>\s*=?)\s*(\d+).*?(\d+(?:[,\.]\d+)?)\s*%'
        open_matches = re.findall(open_pattern, content)
        
        for qty, discount in open_matches:
            rule = {
                'min_qty': int(qty),
                'max_qty': None,
                'discount': float(discount.replace(',', '.')),
                'type': 'open'
            }
            self.parsing_log.append(f'✅ Found: Qty >={qty} → {discount}%')
        
        return self.programs
    
    def extract_product_rules(self, content: str) -> Dict:
        """Extract rules per produk dari konten"""
        
        rules_dict = {}
        
        # Cari blok produk dengan formatnya:
        # NAMA PRODUK | HNA | GRADASI 1 | GRADASI 2 | GRADASI 3
        # atau
        # 1. Acetylcystein 200 mg Kaps | 120.000 | 2-25 | 17.5% | ...
        
        lines = content.split('\n')
        current_product = None
        
        for i, line in enumerate(lines):
            line = line.strip()
            if not line: continue
            
            # Deteksi baris produk (dimulai dengan nomor)
            if re.match(r'^\d+\.\s+', line):
                # Extract nama produk
                match = re.match(r'^\d+\.\s+([A-Za-z0-9\s\-–,()]+?)(?:\s+\d+[,.]?\d*)?$', line)
                if match:
                    current_product = match.group(1).strip()
                    rules_dict[current_product] = []
                    self.parsing_log.append(f'📌 Produk: {current_product}')
            
            # Deteksi baris gradasi/qty/diskon
            elif current_product and re.search(r'\d+\s*(?:-|–)\s*\d+', line):
                # Parse gradasi: 2-25 17.5% 99.900
                qty_match = re.search(r'(\d+)\s*(?:-|–)\s*(\d+)', line)
                disc_match = re.search(r'(\d+(?:[,\.]\d+)?)\s*%', line)
                harga_match = re.findall(r'(\d+(?:[\.]\d+)?)', line)
                
                if qty_match and disc_match:
                    rule = {
                        'min_qty': int(qty_match.group(1)),
                        'max_qty': int(qty_match.group(2)),
                        'discount_pct': float(disc_match.group(1).replace(',', '.')),
                        'type': 'range'
                    }
                    rules_dict[current_product].append(rule)
        
        self.product_rules = rules_dict
        return rules_dict
    
    def get_log(self) -> List[str]:
        """Dapatkan log parsing"""
        return self.parsing_log
    
    def get_summary(self) -> Dict:
        """Dapatkan ringkasan hasil parsing"""
        return {
            'total_programs': len(self.programs),
            'total_products': len(self.product_rules),
            'total_rules': sum(len(r) for r in self.product_rules.values()),
            'programs': list(self.programs.keys()),
            'log_count': len(self.parsing_log)
        }


class DiscountCalculator:
    """Hitung harga akhir berdasarkan discount program"""
    
    def __init__(self, discount_rules: Dict):
        self.rules = discount_rules  # {product_name: [rules]}
    
    def calculate(self, product_name: str, qty: int, hna: float, hna_ppn: float) -> Dict:
        """Hitung harga akhir dengan diskon yang berlaku"""
        
        result = {
            'product_name': product_name,
            'qty': qty,
            'hna': hna,
            'hna_ppn': hna_ppn,
            'discount_pct': 0,
            'final_price': hna_ppn,
            'total_price': hna_ppn * qty,
            'savings': 0,
            'rule_applied': None,
            'status': 'NO_DISCOUNT'
        }
        
        # Cari rules untuk produk
        if product_name not in self.rules:
            return result
        
        rules = self.rules[product_name]
        applied_rule = None
        
        # Cari rule yang sesuai dengan qty
        for rule in rules:
            min_qty = rule.get('min_qty', 0)
            max_qty = rule.get('max_qty')
            rule_type = rule.get('type', 'range')
            
            # Check apakah qty sesuai dengan rule
            if rule_type == 'range':
                if min_qty <= qty <= max_qty:
                    applied_rule = rule
                    break
            elif rule_type == 'open':
                if qty >= min_qty:
                    applied_rule = rule
                    break
        
        if applied_rule:
            discount_pct = applied_rule.get('discount_pct', 0)
            final_price = hna_ppn * (1 - discount_pct / 100)
            total_price = final_price * qty
            savings = (hna_ppn - final_price) * qty
            
            result.update({
                'discount_pct': discount_pct,
                'final_price': round(final_price, 2),
                'total_price': round(total_price, 2),
                'savings': round(savings, 2),
                'rule_applied': applied_rule,
                'status': 'DISCOUNT_APPLIED'
            })
        
        return result
    
    def show_all_discounts(self, product_name: str, hna_ppn: float) -> str:
        """Tampilkan semua opsi diskon untuk produk"""
        
        if product_name not in self.rules:
            return f'❌ Tidak ada program diskon untuk {product_name}'
        
        rules = self.rules[product_name]
        teks = f'📊 *Program Diskon — {product_name}*\n\n'
        
        for i, rule in enumerate(rules, 1):
            min_qty = rule.get('min_qty', 0)
            max_qty = rule.get('max_qty')
            disc = rule.get('discount_pct', 0)
            final = hna_ppn * (1 - disc / 100)
            
            if rule.get('type') == 'open':
                range_txt = f'≥ {min_qty}'
            else:
                range_txt = f'{min_qty}-{max_qty}'
            
            teks += f'{i}. *QTY {range_txt}*\n'
            teks += f'   💰 Diskon: *{disc}%*\n'
            teks += f'   💵 Harga: Rp {int(final):,}\n\n'
        
        return teks


class DiscountDatabase:
    """Database untuk menyimpan & manage program diskon"""
    
    def __init__(self):
        self.programs = {}
        self.products = {}
        self.last_updated = None
    
    def load_from_parser(self, parser: DiscountProgramParser):
        """Load data dari DiscountProgramParser"""
        self.programs = parser.programs
        self.products = parser.product_rules
        self.last_updated = datetime.now()
        return self.get_stats()
    
    def add_program(self, code: str, name: str, rules: List[Dict]):
        """Tambah program diskon baru"""
        self.programs[code] = {
            'code': code,
            'name': name,
            'rules': rules,
            'created_at': datetime.now()
        }
    
    def add_product_rule(self, product_name: str, rule: Dict):
        """Tambah rule untuk produk"""
        if product_name not in self.products:
            self.products[product_name] = []
        self.products[product_name].append(rule)
    
    def get_stats(self) -> Dict:
        """Dapatkan statistik database"""
        return {
            'total_programs': len(self.programs),
            'total_products_with_discount': len(self.products),
            'last_updated': self.last_updated,
            'programs': list(self.programs.keys())
        }
    
    def search_product(self, query: str) -> List[str]:
        """Cari produk dengan discount"""
        results = []
        for prod in self.products.keys():
            if query.upper() in prod.upper():
                results.append(prod)
        return results
    
    def get_product_discount(self, product_name: str) -> List[Dict]:
        """Ambil semua discount rules untuk produk"""
        return self.products.get(product_name, [])


print('✅ Discount Program Parser module loaded!')
