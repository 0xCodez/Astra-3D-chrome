# Astra 3D Chrome

Здесь можно собрать собственный 3D-объект и снять его в стиле Chrome Life. В комплекте есть модель самолёта, заготовка для нового объекта, пять готовых кадров и [пример полёта со звуком](../studies/flight.mp4). Геометрию, небо и свет создаёт код. Кадры из галереи служат примерами.

## Первый запуск на Mac

Нужны Python от 3.11 и Blender 5.x с Cycles. Для объёмных облаков понадобится компилятор C++17, например из Xcode Command Line Tools. Для видео нужны FFmpeg с libx264 и ffprobe.

```sh
git clone https://github.com/0xCodez/Astra-3D-chrome.git
cd Astra-3D-chrome
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python chrome.py doctor
python chrome.py render --take flight --view all
```

В папке `renders/flight` откройте `portrait/120.png`, `clay/120.png` и `wire/120.png`. Это один ракурс в цвете, сером материале и с видимой сеткой. Для проверки без компилятора добавьте `--plain-sky`. Для повторного запуска задайте новое имя через `--take`.

## Своя сцена

```sh
python chrome.py new orbit "Полированное кольцо ловит свет над облаками"
python chrome.py render --project orbit --take test --view all
python chrome.py render --project orbit --take turn --frames 108:132 --movie
```

Команда `new` сохраняет текст как бриф и создаёт модель для проверки света. Замените её своей геометрией в `work/orbit/model.py`. В `look.json` находятся камера, направление солнца, блики и зерно. Сначала добейтесь читаемого силуэта. Затем проверьте, как горизонт отражается в металле при повороте. Чёрные уплотнители, тёмные стёкла и светлые кромки помогут разделить детали.

В `renders/turn/portrait/preview.mp4` будет секунда движения без звука. Для 10 секунд используйте `--frames 0:240 --movie`. Для итогового разрешения 1400 × 1980 добавьте `--quality print`. Перед длинным прогоном проверьте один кадр и место для исходных EXR.

[Управление светом](STYLE.md) · [Как устроена модель](MODELLING.md) · [Проверка и диагностика](../START_HERE.md)
