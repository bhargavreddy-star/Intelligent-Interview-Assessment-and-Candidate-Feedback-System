import { useEffect, useState } from "react";

import {

  Camera,

  Mail,

  Phone,

  User,

  Award,

  Briefcase,

  Clock,

  Calendar,

  Save,

  Loader2,

  RefreshCw,

} from "lucide-react";

import { api } from "../services/api";



// =====================================

// TYPES

// =====================================

interface ProfileResponse {

  success: boolean;

  name: string;

  email: string;

  phone: string;

  profile_pic: string;

  created_at: string;

  level: string;

  career: string;

  career_description: string;

  interview_time: number;

  days_left: number;

  assessment_score: number;

}



interface UpdateProfileRequest {

  name: string;

  phone: string;

  profile_pic: string;

}



// =====================================

// PAGE

// =====================================

export default function Profile() {

  const [loading, setLoading] = useState(true);

  const [saving, setSaving] = useState(false);

  const [refreshing, setRefreshing] = useState(false);



  const [profile, setProfile] =

    useState<ProfileResponse | null>(null);



  const [form, setForm] =

    useState<UpdateProfileRequest>({

      name: "",

      phone: "",

      profile_pic: "",

    });



  const [error, setError] =

    useState("");



// =====================================

// LOAD PROFILE

// =====================================

  const loadProfile = async (

    showRefresh = false

  ) => {

    try {

      if (showRefresh) {

        setRefreshing(true);

      }

      const response =

        await api.getProfile() as ProfileResponse;

      if (!response.success) {

        setError("Unable to load profile.");

        return;

      }

      setProfile(response);

      setForm({

        name: response.name,

        phone: response.phone,

        profile_pic: response.profile_pic,

      });

      setError("");

    }

    catch (err: any) {

      console.error(err);

      setError(

        err.message ||

        "Failed to load profile."

      );

    }

    finally {

      setLoading(false);

      setRefreshing(false);

    }

  };



// =====================================

// SAVE PROFILE

// =====================================

  const saveProfile = async () => {

    try {

      setSaving(true);

      const response: any =

        await api.updateProfile(form);

      if (!response.success) {

        alert(response.message);

        return;

      }

      await loadProfile();

      alert("Profile updated successfully.");

    }

    catch (err: any) {

      console.error(err);

      alert(

        err.message ||

        "Update failed."

      );

    }

    finally {

      setSaving(false);

    }

  };



// =====================================

// INITIAL LOAD

// =====================================

  useEffect(() => {

    loadProfile();

  }, []);



// =====================================

// LOADING

// =====================================

  if (loading) {

    return (

      <div className="min-h-screen flex items-center justify-center bg-slate-950">

        <Loader2

          className="w-12 h-12 text-cyan-400 animate-spin"

        />

      </div>

    );

  }



  if (!profile) {

    return (

      <div className="min-h-screen flex items-center justify-center bg-slate-950">

        <div className="text-center">

          <p className="text-red-400 text-lg">

            {error}

          </p>

        </div>

      </div>

    );

  }
    return (

    <div className="min-h-screen bg-slate-50 text-slate-900">

      {/* ============================= */}

      {/* HEADER */}

      {/* ============================= */}

      <div className="border-b border-slate-200 bg-white">

        <div className="max-w-7xl mx-auto px-8 py-6 flex items-center justify-between">

          <div>

            <h1 className="text-3xl font-bold">

              My Profile

            </h1>

            <p className="text-slate-600 mt-2">

              Manage your AI Interview Assistant profile.

            </p>

          </div>

          <button

            onClick={() => loadProfile(true)}

            disabled={refreshing}

            className="flex items-center gap-2 px-5 py-3 rounded-xl bg-cyan-600 hover:bg-cyan-500 transition"

          >

            <RefreshCw

              className={`w-5 h-5 ${

                refreshing

                  ? "animate-spin"

                  : ""

              }`}

            />

            Refresh

          </button>

        </div>

      </div>



      <div className="max-w-7xl mx-auto p-8 grid lg:grid-cols-3 gap-8">



        {/* ============================= */}

        {/* LEFT CARD */}

        {/* ============================= */}



        <div className="bg-white rounded-3xl border border-slate-200 p-8">



          <div className="flex flex-col items-center">



            <div className="relative">



              <img

                src={

                  form.profile_pic ||

                  "https://ui-avatars.com/api/?background=0891b2&color=ffffff&name=" +

                    encodeURIComponent(profile.name)

                }

                alt="profile"

                className="w-40 h-40 rounded-full object-cover border-4 border-cyan-500"

              />



              <button

                className="absolute bottom-2 right-2 w-10 h-10 rounded-full bg-cyan-600 flex items-center justify-center"

              >

                <Camera className="w-5 h-5" />

              </button>

            </div>



            <h2 className="text-2xl font-bold mt-6">

              {profile.name}

            </h2>



            <p className="text-slate-600 mt-2">

              {profile.email}

            </p>



            <span className="mt-5 px-4 py-2 rounded-full bg-cyan-100 text-cyan-300">

              {profile.level}

            </span>

          </div>



          <div className="mt-10 space-y-5">



            <div className="flex items-center gap-3">

              <Mail className="text-cyan-400 w-5 h-5" />

              <span>{profile.email}</span>

            </div>



            <div className="flex items-center gap-3">

              <Phone className="text-cyan-400 w-5 h-5" />

              <span>

                {profile.phone || "Not Added"}

              </span>

            </div>



            <div className="flex items-center gap-3">

              <Award className="text-cyan-400 w-5 h-5" />

              <span>

                Assessment Score

                {" : "}

                {profile.assessment_score}

              </span>

            </div>



            <div className="flex items-center gap-3">

              <Briefcase className="text-cyan-400 w-5 h-5" />

              <span>{profile.career}</span>

            </div>



            <div className="flex items-center gap-3">

              <Clock className="text-cyan-400 w-5 h-5" />

              <span>

                {profile.interview_time}

                {" Minutes Interview"}

              </span>

            </div>



            <div className="flex items-center gap-3">

              <Calendar className="text-cyan-400 w-5 h-5" />

              <span>

                {profile.days_left}

                {" Days Remaining"}

              </span>

            </div>



          </div>

        </div>
                {/* ============================= */}
        {/* RIGHT SECTION */}
        {/* ============================= */}

        <div className="lg:col-span-2 space-y-8">

          {/* ============================= */}
          {/* EDIT PROFILE */}
          {/* ============================= */}

          <div className="bg-white border border-slate-200 rounded-3xl p-8">

            <h2 className="text-2xl font-bold mb-8">

              Edit Profile

            </h2>

            <div className="grid md:grid-cols-2 gap-6">

              {/* NAME */}

              <div>

                <label className="flex items-center gap-2 text-sm text-slate-600 mb-2">

                  <User className="w-4 h-4" />

                  Full Name

                </label>

                <input

                  type="text"

                  value={form.name}

                  onChange={(e) =>

                    setForm({

                      ...form,

                      name: e.target.value,

                    })

                  }

                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-4 py-3 outline-none focus:border-cyan-500"

                />

              </div>

              {/* PHONE */}

              <div>

                <label className="flex items-center gap-2 text-sm text-slate-600 mb-2">

                  <Phone className="w-4 h-4" />

                  Phone Number

                </label>

                <input

                  type="text"

                  value={form.phone}

                  onChange={(e) =>

                    setForm({

                      ...form,

                      phone: e.target.value,

                    })

                  }

                  className="w-full bg-slate-50 border border-slate-300 rounded-xl px-4 py-3 outline-none focus:border-cyan-500"

                />

              </div>

            </div>

            {/* EMAIL */}

            <div className="mt-6">

              <label className="flex items-center gap-2 text-sm text-slate-600 mb-2">

                <Mail className="w-4 h-4" />

                Email Address

              </label>

              <input

                value={profile.email}

                disabled

                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-4 py-3 text-slate-600 cursor-not-allowed"

              />

            </div>

            {/* PROFILE IMAGE */}

            <div className="mt-6">

              <label className="flex items-center gap-2 text-sm text-slate-600 mb-2">

                <Camera className="w-4 h-4" />

                Profile Picture URL

              </label>

              <input

                value={form.profile_pic}

                onChange={(e) =>

                  setForm({

                    ...form,

                    profile_pic: e.target.value,

                  })

                }

                placeholder="https://example.com/photo.jpg"

                className="w-full bg-slate-50 border border-slate-300 rounded-xl px-4 py-3 outline-none focus:border-cyan-500"

              />

            </div>

            {/* SAVE */}

            <div className="mt-10">

              <button

                onClick={saveProfile}

                disabled={saving}

                className="w-full md:w-auto flex items-center justify-center gap-3 bg-cyan-600 hover:bg-cyan-500 transition px-8 py-3 rounded-xl font-semibold"

              >

                {

                  saving ?

                  <Loader2 className="w-5 h-5 animate-spin" />

                  :

                  <Save className="w-5 h-5" />

                }

                {

                  saving ?

                  "Saving..."

                  :

                  "Save Changes"

                }

              </button>

            </div>

          </div>
                    {/* ============================= */}
          {/* CAREER INFORMATION */}
          {/* ============================= */}

          <div className="bg-white border border-slate-200 rounded-3xl p-8">

            <h2 className="text-2xl font-bold mb-6">

              Career Information

            </h2>

            <div className="grid lg:grid-cols-2 gap-6">

              <div className="bg-slate-50 rounded-2xl p-6">

                <h3 className="text-slate-600 text-sm mb-2">

                  Selected Career

                </h3>

                <p className="text-2xl font-semibold text-cyan-400">

                  {profile.career || "Not Selected"}

                </p>

              </div>

              <div className="bg-slate-50 rounded-2xl p-6">

                <h3 className="text-slate-600 text-sm mb-2">

                  Interview Duration

                </h3>

                <p className="text-2xl font-semibold text-cyan-400">

                  {profile.interview_time} Minutes

                </p>

              </div>

            </div>

            <div className="mt-6 bg-slate-50 rounded-2xl p-6">

              <h3 className="text-slate-600 text-sm mb-3">

                Career Description

              </h3>

              <p className="leading-8 text-slate-700">

                {profile.career_description ||

                  "No description available."}

              </p>

            </div>

          </div>

          {/* ============================= */}
          {/* PERFORMANCE */}
          {/* ============================= */}

          <div className="bg-white border border-slate-200 rounded-3xl p-8">

            <h2 className="text-2xl font-bold mb-8">

              Performance Overview

            </h2>

            <div className="grid md:grid-cols-3 gap-6">

              <div className="bg-slate-50 rounded-2xl p-6">

                <h4 className="text-slate-600 text-sm">

                  Assessment Level

                </h4>

                <p className="mt-3 text-3xl font-bold text-cyan-400">

                  {profile.level}

                </p>

              </div>

              <div className="bg-slate-50 rounded-2xl p-6">

                <h4 className="text-slate-600 text-sm">

                  Assessment Score

                </h4>

                <p className="mt-3 text-3xl font-bold text-green-400">

                  {profile.assessment_score}

                </p>

              </div>

              <div className="bg-slate-50 rounded-2xl p-6">

                <h4 className="text-slate-600 text-sm">

                  Days Remaining

                </h4>

                <p className="mt-3 text-3xl font-bold text-orange-400">

                  {profile.days_left}

                </p>

              </div>

            </div>

          </div>

        </div>

      </div>

    </div>

  );

}