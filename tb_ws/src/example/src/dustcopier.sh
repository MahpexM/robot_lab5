#!/bin/bash
# dustcopier.sh — собирает все .py файлы проекта в один файл для отправки в AI
# Игнорирует __pycache__, .pyc, пустые строки, лишние пробелы

OUTPUT_FILE="project_dump_$(date +%Y%m%d_%H%M%S).txt"
PROJECT_DIR="."

echo "📦 Собираю проект в $OUTPUT_FILE ..."

# Очищаем файл
> "$OUTPUT_FILE"

# Заголовок
echo "========================================" >> "$OUTPUT_FILE"
echo "PROJECT DUMP" >> "$OUTPUT_FILE"
echo "Created: $(date)" >> "$OUTPUT_FILE"
echo "========================================" >> "$OUTPUT_FILE"
echo "" >> "$OUTPUT_FILE"

# Находим все .py файлы, исключая __pycache__
find "$PROJECT_DIR" -name "*.py" -not -path "*/__pycache__/*" | sort | while read -r file; do
    # Пропускаем пустые файлы
    if [ ! -s "$file" ]; then
        echo "⚠️  Пропускаю пустой: $file"
        continue
    fi
    
    echo "📄 Добавляю: $file"
    
    # Разделитель с именем файла
    echo "" >> "$OUTPUT_FILE"
    echo "========================================" >> "$OUTPUT_FILE"
    echo "FILE: $file" >> "$OUTPUT_FILE"
    echo "========================================" >> "$OUTPUT_FILE"
    echo "" >> "$OUTPUT_FILE"
    
    # Содержимое файла
    cat "$file" >> "$OUTPUT_FILE"
    
    # Пустая строка после файла
    echo "" >> "$OUTPUT_FILE"
    echo "" >> "$OUTPUT_FILE"
done

echo ""
echo "✅ Готово! Файл: $OUTPUT_FILE"
echo "📊 Размер: $(du -h "$OUTPUT_FILE" | cut -f1)"
echo "📝 Количество файлов: $(find . -name "*.py" -not -path "*/__pycache__/*" | wc -l)"
