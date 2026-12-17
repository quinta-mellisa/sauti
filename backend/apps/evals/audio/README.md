# STT evaluation audio

Put recordings here as `<lang>_<name>.wav` (16 kHz mono is ideal) with the exact words said in `<lang>_<name>.txt`:

    en_overdue.wav     "Show me overdue invoices for Twiga Distributors"
    sw_unpaid.wav      "Nionyeshe wateja ambao hawajalipa"
    mixed_stock.wav    "Stoo ya laptops imebaki ngapi?"

`lang` is `en`, `sw` or `mixed`. Record 10+ per language, ideally in different voices, with fillers ("eeh... umm...") and some noise.
Run: `python manage.py eval_stt --models auto,sauti-asr,whisper-turbo`
