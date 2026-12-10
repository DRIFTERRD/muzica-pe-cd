"""Scrierea CD-urilor prin Windows (IMAPI2) - fara programe in plus."""
import ctypes
import math
import os
import shutil
import subprocess
import tempfile
from ctypes import POINTER, byref, c_bool, c_uint, c_wchar_p

import comtypes
import comtypes.client as cc

SECTOR = 2352            # octeti intr-un sector de CD audio
MIN_TRACK_SECTORS = 300  # o piesa audio trebuie sa aiba minim 4 secunde (75 sectoare/sec)
PREGAP = 150             # pauza de 2 secunde dintre piese
NO_WINDOW = 0x08000000


class BurnError(Exception):
    """Eroare cu mesaj prietenos, in romana."""


def _libs():
    return cc.GetModule("imapi2.dll"), cc.GetModule("imapi2fs.dll")


def _find_recorder(m):
    master = cc.CreateObject("IMAPI2.MsftDiscMaster2", interface=m.IDiscMaster2)
    if not master.IsSupportedEnvironment or master.Count == 0:
        raise BurnError("Nu am găsit nicio unitate de CD care poate scrie discuri.\n\n"
                        "Calculatorul are nevoie de o unitate DVD/CD (poate fi și una pe USB).")
    rec = cc.CreateObject("IMAPI2.MsftDiscRecorder2", interface=m.IDiscRecorder2)
    rec.InitializeDiscRecorder(master.Item(0))
    return rec


def _check_blank_cd(m, rec):
    data = cc.CreateObject("IMAPI2.MsftDiscFormat2Data", interface=m.IDiscFormat2Data)
    if not data.IsRecorderSupported(rec):
        raise BurnError("Unitatea de CD a acestui calculator nu poate scrie discuri.")
    if not data.IsCurrentMediaSupported(rec):
        raise BurnError("Nu este niciun CD gol în unitate.\n\n"
                        "Puneți un CD gol (CD-R) în calculator și încercați din nou.")
    if not data.MediaHeuristicallyBlank:
        raise BurnError("CD-ul din unitate nu este gol (are deja ceva scris pe el).\n\n"
                        "Puneți un CD nou, gol, și încercați din nou.")


def _stream_from_file(m, path):
    stream = POINTER(m.IStream)()
    STGM_READ_SHARE_DENY_WRITE = 0x00000020
    ctypes.oledll.shlwapi.SHCreateStreamOnFileEx(
        c_wchar_p(path), c_uint(STGM_READ_SHARE_DENY_WRITE), c_uint(0),
        c_bool(False), None, byref(stream))
    return stream


def _to_cd_pcm(ffmpeg, mp3, out):
    """MP3 -> sunet brut de CD (44.1 kHz, 16 biti, stereo), completat la sector intreg."""
    r = subprocess.run([ffmpeg, "-y", "-v", "error", "-i", mp3, "-vn", "-f", "s16le",
                        "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", out],
                       capture_output=True, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise BurnError(f"Nu am putut pregăti melodia:\n{os.path.basename(mp3)}")
    size = os.path.getsize(out)
    sectors = max(MIN_TRACK_SECTORS, math.ceil(size / SECTOR))
    with open(out, "ab") as f:
        f.write(b"\0" * (sectors * SECTOR - size))
    return sectors


def burn_audio_cd(files, ffmpeg, progress):
    """CD audio clasic - merge in orice CD player. progress(text) arata starea."""
    comtypes.CoInitialize()
    tmp = tempfile.mkdtemp(prefix="cd_audio_")
    try:
        m, _ = _libs()
        progress("Caut unitatea de CD...")
        rec = _find_recorder(m)
        _check_blank_cd(m, rec)

        pcm_files, total = [], 0
        for i, f in enumerate(files, 1):
            progress(f"Pregătesc melodia {i} din {len(files)}...")
            out = os.path.join(tmp, f"{i:03}.pcm")
            total += _to_cd_pcm(ffmpeg, f, out) + PREGAP
            pcm_files.append(out)

        tao = cc.CreateObject("IMAPI2.MsftDiscFormat2TrackAtOnce",
                              interface=m.IDiscFormat2TrackAtOnce)
        tao.Recorder = rec
        tao.ClientName = "MuzicaPeCD"
        if not tao.IsCurrentMediaSupported(rec):
            raise BurnError("Acest disc nu poate fi folosit pentru un CD audio.\n"
                            "Folosiți un CD-R gol (nu DVD).")
        progress("Pregătesc CD-ul...")
        tao.PrepareMedia()
        try:
            free = tao.FreeSectorsOnMedia
            if total > free:
                minutes = free // 75 // 60
                raise BurnError(f"Melodiile alese nu încap pe CD.\n\n"
                                f"Pe acest CD încap cam {minutes} de minute. "
                                f"Debifați câteva melodii și încercați din nou.")
            for i, pcm in enumerate(pcm_files, 1):
                progress(f"Scriu melodia {i} din {len(pcm_files)} pe CD...\nNu scoateți discul!")
                tao.AddAudioTrack(_stream_from_file(m, pcm))
        finally:
            progress("Închei CD-ul (durează un minut)...\nNu scoateți discul!")
            tao.ReleaseMedia()
        try:
            rec.EjectMedia()
        except Exception:
            pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        comtypes.CoUninitialize()


def _short_name(i, path):
    stem, ext = os.path.splitext(os.path.basename(path))
    return f"{i:02} - {stem[:50].strip()}{ext}"   # numele lungi nu merg pe CD


def burn_mp3_cd(files, progress):
    """CD cu fisiere MP3 - incap multe melodii, dar nu merge pe orice aparat."""
    comtypes.CoInitialize()
    tmp = tempfile.mkdtemp(prefix="cd_mp3_")
    try:
        m, fsm = _libs()
        progress("Caut unitatea de CD...")
        rec = _find_recorder(m)
        _check_blank_cd(m, rec)

        stage = os.path.join(tmp, "MUZICA")
        os.makedirs(stage)
        for i, f in enumerate(files, 1):
            shutil.copy2(f, os.path.join(stage, _short_name(i, f)))

        progress("Pregătesc CD-ul...")
        image = cc.CreateObject("IMAPI2FS.MsftFileSystemImage", interface=fsm.IFileSystemImage)
        image.ChooseImageDefaults(rec)
        image.FileSystemsToCreate = 1 | 2  # ISO9660 + Joliet: le citesc aproape toate aparatele
        image.VolumeName = "MUZICA"
        try:
            image.Root.AddTree(stage, False)
        except comtypes.COMError:
            raise BurnError("Melodiile alese nu încap pe CD.\nDebifați câteva și încercați din nou.")
        stream = image.CreateResultImage().ImageStream.QueryInterface(m.IStream)

        data = cc.CreateObject("IMAPI2.MsftDiscFormat2Data", interface=m.IDiscFormat2Data)
        data.Recorder = rec
        data.ClientName = "MuzicaPeCD"
        data.ForceMediaToBeClosed = True
        progress("Scriu melodiile pe CD...\nNu scoateți discul!")
        data.Write(stream)
        try:
            rec.EjectMedia()
        except Exception:
            pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        comtypes.CoUninitialize()


def self_test(ffmpeg, sample_mp3):
    """Verifica tot ce se poate verifica fara unitate de CD."""
    m, fsm = _libs()
    cc.CreateObject("IMAPI2.MsftDiscMaster2", interface=m.IDiscMaster2)
    tao = cc.CreateObject("IMAPI2.MsftDiscFormat2TrackAtOnce", interface=m.IDiscFormat2TrackAtOnce)
    tmp = tempfile.mkdtemp()
    try:
        pcm = os.path.join(tmp, "t.pcm")
        sectors = _to_cd_pcm(ffmpeg, sample_mp3, pcm)
        assert os.path.getsize(pcm) % SECTOR == 0
        stream = _stream_from_file(m, pcm)
        try:
            tao.AddAudioTrack(stream)        # fara unitate trebuie sa dea eroare COM, nu TypeError
        except comtypes.COMError:
            pass
        img = cc.CreateObject("IMAPI2FS.MsftFileSystemImage", interface=fsm.IFileSystemImage)
        img.FileSystemsToCreate = 3
        img.Root.AddTree(tmp, False)
        img.CreateResultImage().ImageStream.QueryInterface(m.IStream)
        del stream
        return f"ok, {sectors} sectoare"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
