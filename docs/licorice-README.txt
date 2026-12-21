EVE - từ điển Anh Anh Việt, bản cho Xteink X4 Pro (phần mềm gốc XTOS Licorice)

EVE-licorice.zip     EVE: Anh–Anh–Việt, khoảng 304 nghìn từ
EVE-VA-licorice.zip  EVE-VA: Việt–Anh, 63 nghìn mục

Phần mềm gốc của Xteink tra từ điển qua ứng dụng nhỏ Dictionary:
https://github.com/omer-faruq-xteink/touch-licorice-apps

1. Cài ứng dụng Dictionary (dict.xtapp).
2. Mở trang chuyển đổi của ứng dụng và đưa cho nó file zip này:
   https://omer-faruq-xteink.github.io/touch-licorice-apps/tools/dictionary/
   hoặc chạy trên máy tính:
     python stardict2shards.py EVE out --prefix eve
     python stardict2shards.py EVE-VA out --prefix eveva
3. Ở chế độ USB, chép mọi file trong thư mục kết quả vào XTApps/dict/files/ trên thẻ nhớ.
   Đừng gỡ ứng dụng Dictionary: máy xoá luôn thư mục này khi gỡ.

EVE chuyển thành khoảng 385 file, EVE-VA khoảng 69 file. Thư mục của ứng dụng chứa được 512 file,
nên cài cả hai thì vừa, nhưng không còn chỗ cho một từ điển lớn khác.

Bản này gọn hơn bản cho GoldenDict và CrossInk, vì ứng dụng chỉ hiện chữ thường và cắt mỗi mục
ở 1.500 ký tự:
- Phần nghĩa thông dụng (gắn nhãn AI) đứng đầu mục; mục dài bỏ bớt phần nghĩa đầy đủ của Wiktionary/FVDP
  và các ví dụ trước, để không mục nào bị cắt giữa câu.
- Dạng biến đổi (went, cats, taken) ghi là dạng gì của từ nào, kèm nghĩa chính của từ đó.
- Từ hiếm chỉ có định nghĩa tiếng Anh không có trong bản này.

----------------------------------------------------------------------------------------------------

EVE English–English–Vietnamese dictionary for the Xteink X4 Pro (stock XTOS Licorice firmware)

EVE-licorice.zip     EVE: English–English–Vietnamese, about 304,000 words
EVE-VA-licorice.zip  EVE-VA: Vietnamese–English, 63,000 entries

Xteink's stock firmware looks words up through the Dictionary mini app:
https://github.com/omer-faruq-xteink/touch-licorice-apps

1. Install the Dictionary app (dict.xtapp).
2. Give this zip to the app's converter page,
   https://omer-faruq-xteink.github.io/touch-licorice-apps/tools/dictionary/
   or run on a computer:
     python stardict2shards.py EVE out --prefix eve
     python stardict2shards.py EVE-VA out --prefix eveva
3. In USB mode, copy everything in the output folder into XTApps/dict/files/ on the card.
   Never uninstall the Dictionary app: the firmware deletes that folder with it.

EVE converts to about 385 files and EVE-VA to about 69. The app's folder holds 512 files, so both fit,
but there is no room left for another large dictionary.

This edition is more compact than the GoldenDict and CrossInk ones, because the app shows plain text and
cuts every entry at 1,500 characters:
- The learner section (labelled AI) leads each entry. Long entries give up the full Wiktionary/FVDP senses
  and examples first, so no entry is cut mid-sentence.
- Inflected forms (went, cats, taken) say what they are a form of, with that word's main meaning.
- Rare words that have only an English definition are left out.

Licences: Wiktionary CC BY-SA 4.0/GFDL; FVDP GPL-2.0; Octanove CC BY-SA 4.0; CEFR-J free with citation.
https://github.com/quangnd159/eve-dictionary
