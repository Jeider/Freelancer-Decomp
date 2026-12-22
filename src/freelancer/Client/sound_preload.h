#pragma once

#include <windows.h>
#include <mmsystem.h>
#include <mmreg.h>
#include <msacm.h>
#include <atomic>
#include <condition_variable>
#include <cstdio>
#include <deque>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "runtime_hitch_log.h"

#pragma comment(lib, "msacm32.lib")

namespace SoundPreload
{
    // A speculative failure leaves the normal SoundManager diagnostics to playback.
    enum { kFdumpError, kFdumpWarning };
    inline void FdumpWavLib(int, int, char const*) {}
#include "../../SoundManager/wav_decode.inl"

    constexpr unsigned MiB = 1024 * 1024;
    constexpr unsigned MaxClip = 8 * MiB;

    struct Clip final : FWavSink
    {
        unsigned short Format[4] = {};
        std::vector<unsigned char> Bytes;
        std::atomic<bool> Ready{false};

        unsigned char Consume(unsigned short const* Fmt, void const* Data, unsigned long Size) override
        {
            if (!Fmt[3] || !Size || Size > MaxClip)
                return 0;
            auto Begin = static_cast<unsigned char const*>(Data);
            try
            {
                Bytes.assign(Begin, Begin + Size);
            }
            catch (std::bad_alloc const&)
            {
                return 0;
            }
            memcpy(Format, Fmt, sizeof(Format));
            return 1;
        }
    };

    struct PathOrder
    {
        using is_transparent = void;
        bool operator()(std::string const& A, std::string const& B) const { return _stricmp(A.c_str(), B.c_str()) < 0; }
        bool operator()(char const* A, std::string const& B) const { return _stricmp(A, B.c_str()) < 0; }
        bool operator()(std::string const& A, char const* B) const { return _stricmp(A.c_str(), B) < 0; }
    };

    // Only the client uses the index. Workers publish immutable PCM to their own
    // slot. Replacing a bank drops queued jobs, including on a save reload.
    struct Bank
    {
        explicit Bank(unsigned Limit, unsigned PerClip = MaxClip) : Remaining(Limit), ClipLimit(PerClip) {}
        std::map<std::string, std::shared_ptr<Clip>, PathOrder> Files;
        std::atomic<unsigned> Remaining;
        unsigned ClipLimit;

        Clip* Find(char const* Name) const
        {
            auto It = Files.find(Name);
            if (It != Files.end() && It->second->Ready.load(std::memory_order_acquire))
                return It->second.get();
            return nullptr;
        }
    };

    class Cache
    {
        struct Job
        {
            std::weak_ptr<Bank> Owner;
            std::shared_ptr<Clip> Result;
            std::string Path;
        };

        std::mutex Lock;
        std::condition_variable Wake;
        std::deque<Job> Urgent;
        std::deque<Job> Pending;
        std::thread Workers[2];
        bool Closing = false;

        void Run()
        {
            HACMDRIVER Driver = nullptr;
            std::vector<unsigned char> Source;
            for (;;)
            {
                Job Work;
                {
                    std::unique_lock<std::mutex> Guard(Lock);
                    Wake.wait(Guard, [this] { return Closing || !Urgent.empty() || !Pending.empty(); });
                    if (Closing)
                        break;
                    auto& Queue = Urgent.empty() ? Pending : Urgent;
                    Work = std::move(Queue.front());
                    Queue.pop_front();
                }
                if (Work.Owner.expired())
                    continue;
                try
                {
                    RuntimeHitchScope Timer("preload_wav", Work.Path.c_str());
                    std::unique_ptr<FILE, decltype(&fclose)> File(fopen(Work.Path.c_str(), "rb"), fclose);
                    if (!File || fseek(File.get(), 0, SEEK_END))
                        continue;
                    long Size = ftell(File.get());
                    if (Size < 12 || Size > long(MaxClip) || fseek(File.get(), 0, SEEK_SET))
                        continue;
                    Source.resize(Size);
                    if (fread(Source.data(), 1, Size, File.get()) != size_t(Size))
                        continue;
                    File.reset();
                    if (Work.Owner.expired())
                        continue;
                    Clip& Result = *Work.Result;
                    if (!WavLibDecode({Source.data(), unsigned(Size), 0}, &Result, Driver, MaxClip))
                        continue;

                    auto Owner = Work.Owner.lock();
                    if (!Owner)
                        continue;
                    unsigned Left = Owner->Remaining.load();
                    unsigned Used = unsigned(Result.Bytes.size());
                    if (Used > Owner->ClipLimit)
                    {
                        std::vector<unsigned char>().swap(Result.Bytes);
                        continue;
                    }
                    while (Left >= Used && !Owner->Remaining.compare_exchange_weak(Left, Left - Used)) {}
                    if (Left >= Used)
                        Result.Ready.store(true, std::memory_order_release);
                    else
                        std::vector<unsigned char>().swap(Result.Bytes);
                }
                catch (std::bad_alloc const&)
                {
                    // A miss still has the ordinary synchronous path.
                }
            }
            if (Driver)
                acmDriverClose(Driver, 0);
        }

    public:
        ~Cache() { Stop(); }

        void Stop()
        {
            {
                std::lock_guard<std::mutex> Guard(Lock);
                Closing = true;
                Urgent.clear();
                Pending.clear();
            }
            Wake.notify_all();
            for (auto& Worker : Workers)
                if (Worker.joinable())
                    Worker.join();
        }

        void Add(std::shared_ptr<Bank> const& Owner, char const* Name, char const* Path, bool Priority = false)
        {
            if (Closing || !Owner || !Name || !*Name || !Path || !*Path || Owner->Files.find(Name) != Owner->Files.end())
                return;
            if (!Workers[0].joinable())
            {
                try
                {
                    for (auto& Worker : Workers)
                        Worker = std::thread(&Cache::Run, this);
                }
                catch (std::system_error const&)
                {
                    if (!Workers[0].joinable())
                        return;
                }
            }
            auto Result = std::make_shared<Clip>();
            Owner->Files.emplace(Name, Result);
            {
                std::lock_guard<std::mutex> Guard(Lock);
                auto& Queue = Priority ? Urgent : Pending;
                Queue.push_back({Owner, Result, Path});
            }
            Wake.notify_one();
        }
    };
}
