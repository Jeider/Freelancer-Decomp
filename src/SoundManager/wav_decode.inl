    // Instance block handed to acmDriverEnum by FUN_06ee8d00: {name to match, found id}.
    struct FAcmDriverSearch
    {
        const char* LongName;  // +0
        HACMDRIVERID DriverId; // +4
    };

    // LAB_06ee8c60 ACMDRIVERENUMCB (RET 0xC): 1 = keep enumerating, 0 = stop (match stored).
    BOOL CALLBACK WavLibAcmEnum(HACMDRIVERID DriverId, DWORD_PTR Instance, DWORD /*Support*/)
    {
        FAcmDriverSearch* Search = reinterpret_cast<FAcmDriverSearch*>(Instance);
        if (Search == nullptr || Search->LongName == nullptr) // 06ee8c6f / 06ee8c73
            return TRUE;
        ACMDRIVERDETAILSA Details;
        Details.cbStruct = 0x398;
        if (acmDriverDetailsA(DriverId, &Details, 0) != 0)
            return TRUE;
        // SOUND-ACM-DECODE-ONLY: owner-requested compatibility; remove only on owner instruction.
        if (strcmp(Search->LongName, Details.szLongName) != 0 &&
            strcmp(Details.szLongName, "Fraunhofer IIS MPEG Layer-3 Codec (decode only)") != 0)
            return TRUE;
        Search->DriverId = DriverId;
        return FALSE;
    }

    // FUN_06ee8d00 cdecl: enumerate for LongName, then open whatever id the search left
    // (still 0 when nothing matched - acmDriverOpen then fails).
    HACMDRIVER WavLibOpenAcmDriver(const char* LongName)
    {
        FAcmDriverSearch Search;
        Search.LongName = LongName;
        Search.DriverId = nullptr;
        if (acmDriverEnum(WavLibAcmEnum, reinterpret_cast<DWORD_PTR>(&Search), 0) != 0)
            return nullptr;
        HACMDRIVER Driver = nullptr;
        if (acmDriverOpen(&Driver, Search.DriverId, 0) != 0)
            return nullptr;
        return Driver;
    }

    // FUN_06ee8660: unconditional (the caller FUN_06ee86c0 tests DAT_06eeaf7c first).
    // The name is .data:06eeae38 - the "(advanced)" codec, same as SoundStreamer's.
    void WavLibInitAcmDriver(HACMDRIVER& Driver)
    {
        Driver = WavLibOpenAcmDriver("Fraunhofer IIS MPEG Layer-3 Codec (advanced)");
        if (Driver == nullptr)
            FdumpWavLib(kFdumpError, 0x20, "StreamingSound: missing MP3 codec?");
    }

    // One-slot sink WavLib hands the decoded sound to (slot 0, thiscall, RET 0xC). The only
    // retail implementation is FUN_06ee1240's stack object (FArchetypeWavSink).
    // It is consumed while the file mapping (PCM) or the ACM output buffer is still live.
    class FWavSink
    {
    public:
        virtual unsigned char Consume(const unsigned short* Fmt8, const void* Samples,
                                      unsigned long ByteCount) = 0;
    };

    // FUN_06ee86c0 cdecl: whole-file ACM decode of a compressed WAV; the PCM goes to the sink
    // and is freed afterwards. Trim (encoder delay) and fact (sample count) are honoured only
    // when positive.
    unsigned char WavLibAcmDecode(HACMDRIVER& Driver, const WAVEFORMATEX* Src, const unsigned char* Data, unsigned long DataSize,
                                  unsigned long TrimSamples, unsigned long FactSamples, FWavSink* Sink, unsigned long Limit)
    {
        if (Driver == nullptr) // 06ee86cc
            WavLibInitAcmDriver(Driver);
        ACMSTREAMHEADER Header;
        memset(&Header, 0, sizeof(Header)); // REP STOSD 0x15
        WAVEFORMATEX Dst;                    // retail sets only the tag before the suggest
        Dst.wFormatTag = WAVE_FORMAT_PCM;
        unsigned char bOk = 0;
        HACMSTREAM Acm = nullptr;
        if (acmFormatSuggest(Driver, const_cast<WAVEFORMATEX*>(Src), &Dst, 0x12,
                             ACM_FORMATSUGGESTF_WFORMATTAG) != 0)
            return 0;
        if (acmStreamOpen(&Acm, Driver, const_cast<WAVEFORMATEX*>(Src), &Dst, nullptr, 0, 0,
                          ACM_STREAMOPENF_NONREALTIME) != 0)
            return 0;
        Header.cbStruct = 0x54;
        Header.cbSrcLength = DataSize;
        // Short clips need one complete block. Never read beyond the last data chunk.
        unsigned char* Padded = nullptr;
        if (DataSize < Src->nBlockAlign)
        {
            Padded = static_cast<unsigned char*>(calloc(1, Src->nBlockAlign));
            if (!Padded)
            {
                acmStreamClose(Acm, 0);
                return 0;
            }
            memcpy(Padded, Data, DataSize);
            Data = Padded;
            Header.cbSrcLength = Src->nBlockAlign;
        }
        Header.cbSrcLengthUsed = 0;
        Header.cbDstLength = 0;
        if (acmStreamSize(Acm, Header.cbSrcLength, &Header.cbDstLength, ACM_STREAMSIZEF_SOURCE) == 0 &&
            Header.cbDstLength <= Limit)
        {
            Header.cbDstLength += 0x2000;
            Header.cbDstLengthUsed = 0;
            Header.pbSrc = const_cast<unsigned char*>(Data);
            Header.pbDst = static_cast<unsigned char*>(malloc(Header.cbDstLength));
            if (Header.pbDst != nullptr && acmStreamPrepareHeader(Acm, &Header, 0) == 0)
            {
                if (acmStreamConvert(Acm, &Header, ACM_STREAMCONVERTF_END) != 0 ||
                    Header.cbDstLengthUsed == 0)
                    FdumpWavLib(kFdumpError, 0x119, "WavLib: failed to decompress sound.\n");
                else if (Header.cbSrcLength != Header.cbSrcLengthUsed)
                    FdumpWavLib(kFdumpError, 0x120, "WavLib: did not decode entire sound.\n");
                else
                {
                    unsigned long Used = Header.cbDstLengthUsed;
                    if (Used == Header.cbDstLength)
                        FdumpWavLib(kFdumpWarning, 0x129, "WavLib: possible incomplete ACM decode.\n");
                    // IMUL bits*channels; CDQ/AND 7/ADD/SAR 3 = signed division by 8.
                    const int FrameBytes =
                        (static_cast<int>(Dst.wBitsPerSample) * static_cast<int>(Dst.nChannels)) / 8;
                    const unsigned char* Pcm = Header.pbDst;
                    const int Trim = static_cast<int>(TrimSamples);
                    if (Trim > 0)
                    {
                        const unsigned long Skip = static_cast<unsigned long>(FrameBytes * Trim);
                        if (Skip < Used)
                        {
                            Pcm += Skip; // the pointer advances; nothing is moved
                            Used -= Skip;
                        }
                    }
                    const int Fact = static_cast<int>(FactSamples);
                    if (Fact > 0)
                    {
                        const unsigned long Cap = static_cast<unsigned long>(FrameBytes * Fact);
                        if (Used > Cap)
                            Used = Cap;
                    }
                    unsigned short Fmt8[4];
                    Fmt8[0] = Dst.nChannels;
                    Fmt8[1] = static_cast<unsigned short>(Dst.wBitsPerSample >> 3);
                    Fmt8[2] = static_cast<unsigned short>(Dst.nSamplesPerSec);
                    Fmt8[3] = static_cast<unsigned short>(Fmt8[1] * Fmt8[0]);
                    bOk = Sink->Consume(Fmt8, Pcm, Used);
                }
            }
        }
        // 06ee890d common exit.
        if (Acm != nullptr)
        {
            if (Header.cbStruct != 0)
                acmStreamUnprepareHeader(Acm, &Header, 0);
            if (Header.pbDst != nullptr)
            {
                free(Header.pbDst);
                Header.pbDst = nullptr;
            }
            acmStreamClose(Acm, 0);
        }
        free(Padded);
        return bOk;
    }

    // Caller owns the contiguous WAV bytes and the driver for the duration of this call.
    struct FWavView
    {
        const unsigned char* View;
        unsigned long Size;
        unsigned long Cursor;

        const unsigned char* Range(unsigned long Offset, unsigned long Length) const
        {
            if (Offset > Size || Length > Size - Offset)
                return nullptr;
            return View + Offset;
        }
    };

    unsigned char WavLibDecode(FWavView Map, FWavSink* Sink, HACMDRIVER& Driver,
                               unsigned long Limit = 0xffffffffu - 0x2000u)
    {
        const unsigned long* Riff = reinterpret_cast<const unsigned long*>(Map.Range(0, 0xC));
        if (Riff == nullptr)
            return 0;
        Map.Cursor += 0xC;
        if (Riff[0] != 0x46464952 || Riff[2] != 0x45564157) // "RIFF" / "WAVE"
            return 0;
        // A chunk pointer addresses its 8-byte header; the last chunk of each kind wins.
        const unsigned long* FmtChunk = nullptr;  // ESI
        const unsigned long* FactChunk = nullptr; // EBP
        const unsigned long* TrimChunk = nullptr; // [ESP+0x3C]
        const unsigned long* DataChunk = nullptr; // EBX
        for (;;)
        {
            const unsigned long* Chunk = reinterpret_cast<const unsigned long*>(Map.Range(Map.Cursor, 8));
            if (Chunk == nullptr)
                break;
            Map.Cursor += 8;
            if (Chunk[1] > Map.Size - Map.Cursor)
                return 0;
            const unsigned long Id = Chunk[0];
            if (Id == 0x74636166) // "fact"
                FactChunk = Chunk;
            else if (Id == 0x6D697274) // "trim"
                TrimChunk = Chunk;
            else if (Id == 0x20746D66) // "fmt "
                FmtChunk = Chunk;
            else if (Id == 0x61746164) // "data"
                DataChunk = Chunk;
            Map.Cursor += Chunk[1]; // Retail does not pad odd chunks.
        }
        if (FmtChunk == nullptr || FmtChunk[1] < 16 || DataChunk == nullptr || !DataChunk[1])
            return 0;
        const WAVEFORMATEX* Format = reinterpret_cast<const WAVEFORMATEX*>(FmtChunk + 2);
        const unsigned short Tag = Format->wFormatTag;
        if (Tag != WAVE_FORMAT_PCM && (FmtChunk[1] < 18 || Format->cbSize > FmtChunk[1] - 18))
            return 0;
        unsigned long FactSamples = 0xFFFFFFFF;
        if (FactChunk != nullptr && FactChunk[1] >= 4)
            FactSamples = FactChunk[2];
        unsigned long TrimSamples = 0xFFFFFFFF;
        if (TrimChunk != nullptr && TrimChunk[1] == 4)
            TrimSamples = TrimChunk[2];
        const unsigned char* Samples = reinterpret_cast<const unsigned char*>(DataChunk + 2);
        if (Tag != WAVE_FORMAT_PCM)
        {
            RuntimeHitchScope Hitch("sound_decode", "ACM compressed WAV");
            return WavLibAcmDecode(Driver, Format, Samples, DataChunk[1], TrimSamples, FactSamples, Sink, Limit);
        }
        unsigned short Fmt8[4];
        Fmt8[0] = Format->nChannels;
        Fmt8[1] = static_cast<unsigned short>(Format->wBitsPerSample >> 3);
        Fmt8[2] = static_cast<unsigned short>(Format->nSamplesPerSec);
        Fmt8[3] = static_cast<unsigned short>(Fmt8[1] * Fmt8[0]);
        return Fmt8[3] ? Sink->Consume(Fmt8, Samples, DataChunk[1]) : 0;
    }
